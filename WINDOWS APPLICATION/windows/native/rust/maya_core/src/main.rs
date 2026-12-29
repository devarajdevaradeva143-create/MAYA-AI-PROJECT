//! maya_core — Maya AI native security core.
//!
//! Zero external crates: SHA-256, HMAC-SHA256, PBKDF2-HMAC-SHA256 and OS
//! randomness implemented with the Rust standard library only.
//!
//! Protocol (one request per stdin line, one reply per stdout line):
//!
//! ```text
//! <id>|<command>|<arg>|<arg>|...
//! <id>|OK|<payload>
//! <id>|ERR|<message>
//! ```
//!
//! Binary values (passwords, salts, keys, data) travel hex-encoded so secrets
//! never appear on the command line or in plain text on the pipe. The Python
//! bridge keeps one process alive and reuses it for every request.

use std::io::{self, BufRead, BufWriter, Write};
use std::process::ExitCode;

const VERSION: &str = env!("CARGO_PKG_VERSION");
const MAX_ITERATIONS: u32 = 5_000_000;
const MAX_DKLEN: usize = 1024;
const MAX_HEX_BYTES: usize = 4 * 1024 * 1024;
const MAX_RANDOM_BYTES: usize = 1024;

// ── SHA-256 ────────────────────────────────────────────────────────────────

const K: [u32; 64] = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];

const H0: [u32; 8] = [
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
];

#[derive(Clone)]
struct Sha256 {
    state: [u32; 8],
    buffer: [u8; 64],
    buffer_len: usize,
    total_len: u64,
}

impl Sha256 {
    fn new() -> Self {
        Self {
            state: H0,
            buffer: [0u8; 64],
            buffer_len: 0,
            total_len: 0,
        }
    }

    fn compress(state: &mut [u32; 8], block: &[u8; 64]) {
        let mut w = [0u32; 64];
        for (i, chunk) in block.chunks_exact(4).enumerate() {
            w[i] = u32::from_be_bytes([chunk[0], chunk[1], chunk[2], chunk[3]]);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16]
                .wrapping_add(s0)
                .wrapping_add(w[i - 7])
                .wrapping_add(s1);
        }

        let mut a = state[0];
        let mut b = state[1];
        let mut c = state[2];
        let mut d = state[3];
        let mut e = state[4];
        let mut f = state[5];
        let mut g = state[6];
        let mut h = state[7];

        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let temp1 = h
                .wrapping_add(s1)
                .wrapping_add(ch)
                .wrapping_add(K[i])
                .wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let temp2 = s0.wrapping_add(maj);

            h = g;
            g = f;
            f = e;
            e = d.wrapping_add(temp1);
            d = c;
            c = b;
            b = a;
            a = temp1.wrapping_add(temp2);
        }

        state[0] = state[0].wrapping_add(a);
        state[1] = state[1].wrapping_add(b);
        state[2] = state[2].wrapping_add(c);
        state[3] = state[3].wrapping_add(d);
        state[4] = state[4].wrapping_add(e);
        state[5] = state[5].wrapping_add(f);
        state[6] = state[6].wrapping_add(g);
        state[7] = state[7].wrapping_add(h);
    }

    fn update(&mut self, mut data: &[u8]) {
        self.total_len = self.total_len.wrapping_add(data.len() as u64);

        if self.buffer_len > 0 {
            let need = 64 - self.buffer_len;
            let take = need.min(data.len());
            self.buffer[self.buffer_len..self.buffer_len + take].copy_from_slice(&data[..take]);
            self.buffer_len += take;
            data = &data[take..];
            if self.buffer_len == 64 {
                let block = self.buffer;
                Self::compress(&mut self.state, &block);
                self.buffer_len = 0;
            }
        }

        while data.len() >= 64 {
            let mut block = [0u8; 64];
            block.copy_from_slice(&data[..64]);
            Self::compress(&mut self.state, &block);
            data = &data[64..];
        }

        if !data.is_empty() {
            self.buffer[..data.len()].copy_from_slice(data);
            self.buffer_len = data.len();
        }
    }

    fn finalize(mut self) -> [u8; 32] {
        let bit_len = self.total_len.wrapping_mul(8);

        self.buffer[self.buffer_len] = 0x80;
        self.buffer_len += 1;

        if self.buffer_len > 56 {
            for byte in &mut self.buffer[self.buffer_len..] {
                *byte = 0;
            }
            let block = self.buffer;
            Self::compress(&mut self.state, &block);
            self.buffer_len = 0;
        }

        for byte in &mut self.buffer[self.buffer_len..56] {
            *byte = 0;
        }
        self.buffer[56..64].copy_from_slice(&bit_len.to_be_bytes());
        let block = self.buffer;
        Self::compress(&mut self.state, &block);

        let mut out = [0u8; 32];
        for (i, word) in self.state.iter().enumerate() {
            out[i * 4..i * 4 + 4].copy_from_slice(&word.to_be_bytes());
        }
        out
    }

    fn digest(data: &[u8]) -> [u8; 32] {
        let mut hasher = Self::new();
        hasher.update(data);
        hasher.finalize()
    }
}

// ── HMAC-SHA256 ────────────────────────────────────────────────────────────

/// Precomputed inner/outer SHA-256 states for one key. Cloning the states
/// avoids re-hashing the ipad/opad blocks on every PBKDF2 iteration.
struct HmacKey {
    inner: Sha256,
    outer: Sha256,
}

impl HmacKey {
    fn new(key: &[u8]) -> Self {
        let mut block = [0u8; 64];
        if key.len() > 64 {
            block[..32].copy_from_slice(&Sha256::digest(key));
        } else {
            block[..key.len()].copy_from_slice(key);
        }
        let mut ipad = [0x36u8; 64];
        let mut opad = [0x5cu8; 64];
        for i in 0..64 {
            ipad[i] ^= block[i];
            opad[i] ^= block[i];
        }
        let mut inner = Sha256::new();
        inner.update(&ipad);
        let mut outer = Sha256::new();
        outer.update(&opad);
        Self { inner, outer }
    }

    fn mac(&self, data: &[u8]) -> [u8; 32] {
        let mut inner = self.inner.clone();
        inner.update(data);
        let inner_hash = inner.finalize();
        let mut outer = self.outer.clone();
        outer.update(&inner_hash);
        outer.finalize()
    }
}

fn hmac_sha256(key: &[u8], data: &[u8]) -> [u8; 32] {
    HmacKey::new(key).mac(data)
}

// ── PBKDF2-HMAC-SHA256 ─────────────────────────────────────────────────────

fn pbkdf2_hmac_sha256(
    password: &[u8],
    salt: &[u8],
    iterations: u32,
    dklen: usize,
) -> Result<Vec<u8>, String> {
    if iterations == 0 {
        return Err("iterations must be >= 1".to_string());
    }
    if iterations > MAX_ITERATIONS {
        return Err(format!("iterations too large (max {MAX_ITERATIONS})"));
    }
    if dklen == 0 {
        return Err("dklen must be >= 1".to_string());
    }
    if dklen > MAX_DKLEN {
        return Err(format!("dklen too large (max {MAX_DKLEN})"));
    }

    let key = HmacKey::new(password);
    let block_count = dklen.div_ceil(32);
    let mut out = Vec::with_capacity(dklen);
    let mut salt_block = Vec::with_capacity(salt.len() + 4);

    for block_index in 1..=block_count as u32 {
        salt_block.clear();
        salt_block.extend_from_slice(salt);
        salt_block.extend_from_slice(&block_index.to_be_bytes());

        let mut u = key.mac(&salt_block);
        let mut t = u;
        for _ in 1..iterations {
            u = key.mac(&u);
            for j in 0..32 {
                t[j] ^= u[j];
            }
        }
        let take = (dklen - out.len()).min(32);
        out.extend_from_slice(&t[..take]);
    }
    Ok(out)
}

// ── Hex helpers ────────────────────────────────────────────────────────────

fn hex_encode(bytes: &[u8]) -> String {
    const TABLE: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(bytes.len() * 2);
    for &byte in bytes {
        out.push(TABLE[(byte >> 4) as usize] as char);
        out.push(TABLE[(byte & 0x0f) as usize] as char);
    }
    out
}

fn hex_nibble(byte: u8) -> Result<u8, String> {
    match byte {
        b'0'..=b'9' => Ok(byte - b'0'),
        b'a'..=b'f' => Ok(byte - b'a' + 10),
        b'A'..=b'F' => Ok(byte - b'A' + 10),
        _ => Err("invalid hex digit".to_string()),
    }
}

fn hex_decode(text: &str) -> Result<Vec<u8>, String> {
    if text.len() % 2 != 0 {
        return Err("hex length must be even".to_string());
    }
    if text.len() / 2 > MAX_HEX_BYTES {
        return Err("hex payload too large".to_string());
    }
    let bytes = text.as_bytes();
    let mut out = Vec::with_capacity(bytes.len() / 2);
    let mut i = 0;
    while i < bytes.len() {
        let hi = hex_nibble(bytes[i])?;
        let lo = hex_nibble(bytes[i + 1])?;
        out.push((hi << 4) | lo);
        i += 2;
    }
    Ok(out)
}

// ── OS random ──────────────────────────────────────────────────────────────

#[cfg(windows)]
#[link(name = "advapi32")]
unsafe extern "system" {
    fn SystemFunction036(pb_buffer: *mut u8, cb_buffer: u32) -> u8;
}

#[cfg(windows)]
fn os_random(buffer: &mut [u8]) -> bool {
    if buffer.is_empty() {
        return true;
    }
    if buffer.len() > u32::MAX as usize {
        return false;
    }
    // SAFETY: `buffer` is valid for writes for its whole length and the call
    // only fills that many bytes.
    unsafe { SystemFunction036(buffer.as_mut_ptr(), buffer.len() as u32) != 0 }
}

#[cfg(not(windows))]
fn os_random(buffer: &mut [u8]) -> bool {
    use std::io::Read;
    match std::fs::File::open("/dev/urandom") {
        Ok(mut file) => file.read_exact(buffer).is_ok(),
        Err(_) => false,
    }
}

// ── Request protocol ───────────────────────────────────────────────────────

fn parse_u32(text: &str, label: &str) -> Result<u32, String> {
    text.parse::<u32>()
        .map_err(|_| format!("invalid {label}"))
}

fn parse_usize(text: &str, label: &str) -> Result<usize, String> {
    text.parse::<usize>()
        .map_err(|_| format!("invalid {label}"))
}

fn dispatch(cmd: &str, args: &[&str]) -> Result<String, String> {
    match cmd {
        "info" => {
            if !args.is_empty() {
                return Err("info takes no arguments".to_string());
            }
            Ok(format!(
                "name=maya_core;version={VERSION};abi=1;features=pbkdf2_sha256,sha256,hmac_sha256,random,persistent"
            ))
        }
        "pbkdf2" => {
            if args.len() != 4 {
                return Err(
                    "usage: pbkdf2|iterations|dklen|password_hex|salt_hex".to_string()
                );
            }
            let iterations = parse_u32(args[0], "iterations")?;
            let dklen = parse_usize(args[1], "dklen")?;
            let password = hex_decode(args[2])?;
            let salt = hex_decode(args[3])?;
            let digest = pbkdf2_hmac_sha256(&password, &salt, iterations, dklen)?;
            Ok(hex_encode(&digest))
        }
        "sha256" => {
            if args.len() != 1 {
                return Err("usage: sha256|data_hex".to_string());
            }
            let data = hex_decode(args[0])?;
            Ok(hex_encode(&Sha256::digest(&data)))
        }
        "hmac" => {
            if args.len() != 2 {
                return Err("usage: hmac|key_hex|data_hex".to_string());
            }
            let key = hex_decode(args[0])?;
            let data = hex_decode(args[1])?;
            Ok(hex_encode(&hmac_sha256(&key, &data)))
        }
        "random" => {
            if args.len() != 1 {
                return Err("usage: random|nbytes".to_string());
            }
            let nbytes = parse_usize(args[0], "nbytes")?;
            if nbytes == 0 || nbytes > MAX_RANDOM_BYTES {
                return Err(format!("nbytes must be 1..={MAX_RANDOM_BYTES}"));
            }
            let mut buffer = vec![0u8; nbytes];
            if !os_random(&mut buffer) {
                return Err("operating system random source failed".to_string());
            }
            Ok(hex_encode(&buffer))
        }
        other => Err(format!("unknown command: {other}")),
    }
}

fn handle_line(line: &str) -> Option<String> {
    let trimmed = line.trim();
    if trimmed.is_empty() {
        return None;
    }
    let fields: Vec<&str> = trimmed.split('|').collect();
    if fields.len() < 2 {
        return Some("err|ERR|malformed request".to_string());
    }
    let id = fields[0].trim();
    let id_ok = !id.is_empty()
        && id.len() <= 32
        && id
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'_');
    if !id_ok {
        return Some("err|ERR|invalid request id".to_string());
    }
    let cmd = fields[1];
    let args = &fields[2..];
    Some(match dispatch(cmd, args) {
        Ok(payload) => format!("{id}|OK|{payload}"),
        Err(message) => {
            let clean: String = message
                .chars()
                .map(|c| {
                    if c == '|' || c == '\n' || c == '\r' {
                        ' '
                    } else {
                        c
                    }
                })
                .collect();
            format!("{id}|ERR|{clean}")
        }
    })
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Some(first) = args.first() {
        match first.as_str() {
            "--version" | "-V" | "version" => {
                println!("maya_core {VERSION}");
                return ExitCode::SUCCESS;
            }
            "--help" | "-h" | "help" => {
                println!("maya_core {VERSION} — Maya AI native security sidecar");
                println!("Usage: maya_core [--version] [--help]");
                println!(
                    "Without arguments, reads pipe-delimited requests on stdin and writes replies on stdout."
                );
                return ExitCode::SUCCESS;
            }
            other => {
                eprintln!("maya_core: unknown argument '{other}' (try --help)");
                return ExitCode::FAILURE;
            }
        }
    }

    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = BufWriter::new(stdout.lock());
    for line in stdin.lock().lines() {
        let line = match line {
            Ok(value) => value,
            Err(_) => break,
        };
        if let Some(reply) = handle_line(&line) {
            if writeln!(out, "{reply}").is_err() {
                break;
            }
            if out.flush().is_err() {
                break;
            }
        }
    }
    ExitCode::SUCCESS
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sha256_known_vectors() {
        assert_eq!(
            hex_encode(&Sha256::digest(b"")),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );
        assert_eq!(
            hex_encode(&Sha256::digest(b"abc")),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
        assert_eq!(
            hex_encode(&Sha256::digest(
                b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"
            )),
            "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"
        );
    }

    #[test]
    fn hmac_rfc4231_vectors() {
        let key = [0x0bu8; 20];
        assert_eq!(
            hex_encode(&hmac_sha256(&key, b"Hi There")),
            "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"
        );
        assert_eq!(
            hex_encode(&hmac_sha256(b"Jefe", b"what do ya want for nothing?")),
            "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"
        );
    }

    #[test]
    fn pbkdf2_sha256_vectors() {
        assert_eq!(
            hex_encode(&pbkdf2_hmac_sha256(b"password", b"salt", 1, 32).unwrap()),
            "120fb6cffcf8b32c43e7225256c4f837a86548c92ccc35480805987cb70be17b"
        );
        assert_eq!(
            hex_encode(&pbkdf2_hmac_sha256(b"password", b"salt", 2, 32).unwrap()),
            "ae4d0c95af6b46d32d0adff928f06dd02a303f8ef3c251dfd6e2d85a95474c43"
        );
        assert_eq!(
            hex_encode(&pbkdf2_hmac_sha256(b"password", b"salt", 4096, 32).unwrap()),
            "c5e478d59288c841aa530db6845c4c8d962893a001ce4e11a4963873aa98134a"
        );
        assert_eq!(
            hex_encode(
                &pbkdf2_hmac_sha256(
                    b"passwordPASSWORDpassword",
                    b"saltSALTsaltSALTsaltSALTsaltSALTsalt",
                    4096,
                    40
                )
                .unwrap()
            ),
            "348c89dbcbd32b2f32d814b8116e84cf2b17347ebc1800181c4e2a1fb8dd53e1c635518c7dac47e9"
        );
    }

    #[test]
    fn protocol_roundtrip() {
        let reply = handle_line("7|pbkdf2|1|32|70617373776f7264|73616c74").unwrap();
        assert_eq!(
            reply,
            "7|OK|120fb6cffcf8b32c43e7225256c4f837a86548c92ccc35480805987cb70be17b"
        );
        let reply = handle_line("8|sha256|616263").unwrap();
        assert_eq!(
            reply,
            "8|OK|ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
        let reply = handle_line("9|nope").unwrap();
        assert!(reply.starts_with("9|ERR|"));
    }

    #[test]
    fn invalid_requests_are_rejected() {
        assert!(handle_line("").is_none());
        assert!(handle_line("10|pbkdf2|0|32||").unwrap().contains("|ERR|"));
        assert!(handle_line("11|pbkdf2|10|32|zz|").unwrap().contains("|ERR|"));
        assert!(handle_line("12|random|0").unwrap().contains("|ERR|"));
        assert!(hex_decode("abc").is_err());
    }

    #[test]
    fn info_reports_version() {
        let reply = handle_line("1|info").unwrap();
        assert!(reply.contains(&format!("version={VERSION}")));
    }
}
