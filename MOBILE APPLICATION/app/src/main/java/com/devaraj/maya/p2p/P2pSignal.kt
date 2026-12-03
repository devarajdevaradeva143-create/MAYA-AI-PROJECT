package com.devaraj.maya.p2p

import org.json.JSONException
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.security.KeyFactory
import java.security.MessageDigest
import java.security.Signature
import java.security.spec.X509EncodedKeySpec
import java.util.Base64

internal const val SIGNAL_TTL_SECONDS = 120L

/** A verified v3 offer or answer. */
data class P2pSignalPayload(
    val kind: String,
    val sdp: String,
    val sid: String,
    val exp: Long,
    val deviceId: String,
    val deviceName: String,
    val publicKeyB64: String,
    val fingerprint: String,
    val offerHash: String,
    val canonical: ByteArray,
)

/**
 * Signed offer/answer signaling codec (v3), byte-compatible with
 * `JARVIS/custom/tools/p2p.py`. Private keys never appear in a payload.
 */
object P2pSignal {
    private const val VERSION = 3
    private const val OFFER_KIND = "maya-p2p-offer"
    private const val ANSWER_KIND = "maya-p2p-answer"

    fun encodeOffer(
        identity: P2pIdentity,
        sdp: String,
        sid: String,
        exp: Long,
        offerHash: String = "",
    ): String = encode(identity, OFFER_KIND, "offer", sdp, sid, exp, offerHash)

    fun encodeAnswer(
        identity: P2pIdentity,
        sdp: String,
        sid: String,
        exp: Long,
        offerHash: String,
    ): String = encode(identity, ANSWER_KIND, "answer", sdp, sid, exp, offerHash)

    fun decodeOffer(
        text: String,
        expectedPeerPublicKey: String? = null,
        consume: Boolean = true,
    ): P2pSignalPayload =
        decode(text, OFFER_KIND, "offer", expectedPeerPublicKey, null, consume)

    fun decodeAnswer(
        text: String,
        expectedPeerPublicKey: String? = null,
        expectedOfferHash: String? = null,
    ): P2pSignalPayload =
        decode(text, ANSWER_KIND, "answer", expectedPeerPublicKey, expectedOfferHash, true)

    /** Six hex chars derived from both public keys; compare out of band. */
    fun shortAuthString(publicKeyA: String, publicKeyB: String): String {
        val a = Base64.getDecoder().decode(publicKeyA)
        val b = Base64.getDecoder().decode(publicKeyB)
        val first = if (compareUnsigned(a, b) <= 0) a else b
        val second = if (first === a) b else a
        val digest = MessageDigest.getInstance("SHA-256")
        digest.update("maya-sas-v1".toByteArray(Charsets.UTF_8))
        digest.update(first)
        digest.update(second)
        val hex = digest.digest().joinToString("") { "%02x".format(it) }.take(6).uppercase()
        return "${hex.take(3)}-${hex.drop(3)}"
    }

    private fun encode(
        identity: P2pIdentity,
        kind: String,
        type: String,
        sdp: String,
        sid: String,
        exp: Long,
        offerHash: String,
    ): String {
        val canonical = P2pCanonical.signal(
            kind = kind,
            sdp = sdp,
            sid = sid,
            exp = exp,
            publicKeyB64 = identity.publicKeyB64,
            deviceId = identity.deviceId,
            deviceName = identity.deviceName,
            offerHash = offerHash,
        )
        val json = JSONObject()
            .put("v", VERSION)
            .put("kind", kind)
            .put("type", type)
            .put("sdp", sdp)
            .put("sid", sid)
            .put("exp", exp)
            .put("did", identity.deviceId)
            .put("name", identity.deviceName)
            .put("pub", identity.publicKeyB64)
            .put("fp", identity.fingerprint)
            .put("sig", identity.sign(canonical))
            .put("offer_hash", offerHash)
            .toString()
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(json.toByteArray(Charsets.UTF_8))
    }

    private fun decode(
        text: String,
        kind: String,
        type: String,
        expectedPeerPublicKey: String?,
        expectedOfferHash: String?,
        consume: Boolean,
    ): P2pSignalPayload {
        val raw = try {
            Base64.getUrlDecoder().decode(text)
        } catch (e: IllegalArgumentException) {
            throw IllegalArgumentException("Not valid base64url signaling payload", e)
        }
        val obj = try {
            JSONObject(String(raw, Charsets.UTF_8))
        } catch (e: JSONException) {
            throw IllegalArgumentException("Signaling payload is not valid JSON", e)
        }

        val version = obj.opt("v")
        if (version !is Number || version.toInt() != VERSION) {
            throw IllegalArgumentException("Unsupported signaling version")
        }
        if (obj.optString("kind") != kind || obj.optString("type") != type) {
            throw IllegalArgumentException("Not a Maya P2P $type signal")
        }

        val sdp = requiredString(obj, "sdp")
        val sid = requiredString(obj, "sid")
        val did = obj.optString("did")
        val name = obj.optString("name")
        val pub = requiredString(obj, "pub")
        val fp = requiredString(obj, "fp")
        val sig = requiredString(obj, "sig")
        val offerHash = obj.optString("offer_hash", "")
        if (sdp.isEmpty() || sid.isEmpty() || pub.isEmpty() || sig.isEmpty()) {
            throw IllegalArgumentException("Signal fields are empty")
        }

        val expValue = obj.opt("exp")
        val exp = when (expValue) {
            is Number -> expValue.toLong()
            is String -> expValue.toLongOrNull()
                ?: throw IllegalArgumentException("Signal expiry is invalid")
            else -> throw IllegalArgumentException("Signal expiry is missing")
        }
        if (exp <= System.currentTimeMillis() / 1000L) {
            throw IllegalArgumentException("Signal expired")
        }
        if (fp.length != 32 || P2pCanonical.fingerprint(pub) != fp) {
            throw IllegalArgumentException("Signal fingerprint mismatch")
        }
        if (!expectedPeerPublicKey.isNullOrBlank() && pub != expectedPeerPublicKey) {
            throw IllegalArgumentException("Signal is from a different device")
        }
        if (kind == ANSWER_KIND) {
            if (offerHash.length != 64) {
                throw IllegalArgumentException("Answer is not bound to an offer")
            }
            if (!expectedOfferHash.isNullOrBlank() && offerHash != expectedOfferHash) {
                throw IllegalArgumentException("Answer does not match this offer")
            }
        }

        val canonical = P2pCanonical.signal(
            kind = kind,
            sdp = sdp,
            sid = sid,
            exp = exp,
            publicKeyB64 = pub,
            deviceId = did,
            deviceName = name,
            offerHash = offerHash,
        )
        if (!verify(pub, sig, canonical)) {
            throw IllegalArgumentException("Signal signature is invalid")
        }
        if (consume) consumeSignal(kind, sid, exp)
        return P2pSignalPayload(
            kind = kind,
            sdp = sdp,
            sid = sid,
            exp = exp,
            deviceId = did,
            deviceName = name,
            publicKeyB64 = pub,
            fingerprint = fp,
            offerHash = offerHash,
            canonical = canonical,
        )
    }

    private fun verify(publicKeyB64: String, signatureB64: String, data: ByteArray): Boolean {
        return try {
            val der = Base64.getDecoder().decode(publicKeyB64)
            val key = KeyFactory.getInstance("EC")
                .generatePublic(X509EncodedKeySpec(der))
            val verifier = Signature.getInstance("SHA256withECDSA")
            verifier.initVerify(key)
            verifier.update(data)
            verifier.verify(Base64.getDecoder().decode(signatureB64))
        } catch (_: Exception) {
            false
        }
    }

    private fun requiredString(obj: JSONObject, key: String): String =
        obj.opt(key) as? String ?: throw IllegalArgumentException("Signal field '$key' is invalid")

    private fun compareUnsigned(a: ByteArray, b: ByteArray): Int {
        val shared = minOf(a.size, b.size)
        for (index in 0 until shared) {
            val left = a[index].toInt() and 0xff
            val right = b[index].toInt() and 0xff
            if (left != right) return left - right
        }
        return a.size - b.size
    }

    private val usedSignals = HashMap<String, Long>()
    private val usedLock = Any()

    /** One accepted offer/answer per session id until expiry (replay guard). */
    private fun consumeSignal(kind: String, sid: String, exp: Long) {
        val now = System.currentTimeMillis() / 1000L
        synchronized(usedLock) {
            usedSignals.entries.removeIf { it.value <= now }
            val key = "$kind:$sid"
            if (usedSignals.containsKey(key)) {
                throw IllegalArgumentException("This signaling code was already used")
            }
            usedSignals[key] = exp
        }
    }
}

/**
 * Canonical bytes covered by the ECDSA signature. Length-prefixed fields avoid separator
 * ambiguity; the SDP is hashed so the signed transcript stays compact.
 */
object P2pCanonical {
    private const val DOMAIN = "maya-p2p-v3"

    fun signal(
        kind: String,
        sdp: String,
        sid: String,
        exp: Long,
        publicKeyB64: String,
        deviceId: String,
        deviceName: String,
        offerHash: String = "",
    ): ByteArray {
        val sdpHash = sha256Hex(sdp.toByteArray(Charsets.UTF_8)).toByteArray(Charsets.US_ASCII)
        val out = ByteArrayOutputStream()
        out.write(DOMAIN.toByteArray(Charsets.US_ASCII))
        listOf(
            kind.toByteArray(Charsets.UTF_8),
            sid.toByteArray(Charsets.UTF_8),
            exp.toString().toByteArray(Charsets.US_ASCII),
            sdpHash,
            publicKeyB64.toByteArray(Charsets.US_ASCII),
            deviceId.toByteArray(Charsets.UTF_8),
            deviceName.toByteArray(Charsets.UTF_8),
            offerHash.toByteArray(Charsets.US_ASCII),
        ).forEach { part ->
            out.write(byteArrayOf(
                (part.size ushr 24).toByte(),
                (part.size ushr 16).toByte(),
                (part.size ushr 8).toByte(),
                part.size.toByte(),
            ))
            out.write(part)
        }
        return out.toByteArray()
    }

    fun fingerprint(publicKeyB64: String): String {
        val der = Base64.getDecoder().decode(publicKeyB64)
        return sha256Hex(der).take(32)
    }

    fun offerHash(canonical: ByteArray): String = sha256Hex(canonical)

    private fun sha256Hex(data: ByteArray): String =
        MessageDigest.getInstance("SHA-256")
            .digest(data)
            .joinToString("") { "%02x".format(it) }
}
