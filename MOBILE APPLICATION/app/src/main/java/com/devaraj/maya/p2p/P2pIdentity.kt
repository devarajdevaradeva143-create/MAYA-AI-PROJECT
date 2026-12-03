package com.devaraj.maya.p2p

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.MessageDigest
import java.security.Signature
import java.security.spec.ECGenParameterSpec
import java.util.Base64

/**
 * Persistent P-256 identity for internet P2P signaling.
 *
 * The private key never leaves Android Keystore. Only the DER-encoded public key and its
 * 32-hex fingerprint are shared inside signed offer/answer payloads.
 */
class P2pIdentity private constructor(
    val deviceId: String,
    val deviceName: String,
    val publicKeyB64: String,
    val fingerprint: String,
    private val alias: String,
) {
    /** Sign canonical bytes; returns standard base64 of the DER ECDSA signature. */
    fun sign(data: ByteArray): String {
        val store = KeyStore.getInstance(KEYSTORE).apply { load(null) }
        val key = store.getKey(alias, null) as? java.security.PrivateKey
            ?: throw IllegalStateException("P2P identity key is missing")
        val signer = Signature.getInstance("SHA256withECDSA")
        signer.initSign(key)
        signer.update(data)
        return Base64.getEncoder().encodeToString(signer.sign())
    }

    companion object {
        private const val KEYSTORE = "AndroidKeyStore"
        private const val ALIAS = "maya_p2p_identity_v3"

        fun loadOrCreate(context: Context, deviceId: String, deviceName: String): P2pIdentity {
            val store = KeyStore.getInstance(KEYSTORE).apply { load(null) }
            if (!store.containsAlias(ALIAS)) {
                val generator = KeyPairGenerator.getInstance(
                    KeyProperties.KEY_ALGORITHM_EC,
                    KEYSTORE,
                )
                generator.initialize(
                    KeyGenParameterSpec.Builder(
                        ALIAS,
                        KeyProperties.PURPOSE_SIGN or KeyProperties.PURPOSE_VERIFY,
                    )
                        .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
                        .setDigests(KeyProperties.DIGEST_SHA256)
                        .setUserAuthenticationRequired(false)
                        .build(),
                )
                generator.generateKeyPair()
            }
            val certificate = store.getCertificate(ALIAS)
                ?: throw IllegalStateException("P2P identity certificate is missing")
            val publicDer = certificate.publicKey.encoded
            val publicB64 = Base64.getEncoder().encodeToString(publicDer)
            val fingerprint = MessageDigest.getInstance("SHA-256")
                .digest(publicDer)
                .joinToString("") { "%02x".format(it) }
                .take(32)
            val resolvedId = deviceId.trim().ifBlank { "maya-${fingerprint.take(12)}" }
            return P2pIdentity(
                deviceId = resolvedId,
                deviceName = deviceName.trim(),
                publicKeyB64 = publicB64,
                fingerprint = fingerprint,
                alias = ALIAS,
            )
        }
    }
}
