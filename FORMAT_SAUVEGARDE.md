# LibreGED encrypted backup envelope — format v1 (alpha3)

The plaintext payload is the existing ZIP backup, with format-1 JSON manifest, SHA-256 file hashes and SQLite integrity validation. The complete payload is encrypted, including its manifest and filenames. This document describes the initial `.lgbak` format; it is not an independent security audit.

## Binary layout

All integers are unsigned big-endian. Header (40 bytes):

| Offset | Bytes | Value |
|---:|---:|---|
| 0 | 8 | ASCII `LGBAK3` followed by CR LF (`4c 47 42 41 4b 33 0d 0a`) |
| 8 | 16 | Random salt, from OS CSPRNG |
| 24 | 8 | Random nonce prefix, from OS CSPRNG |
| 32 | 8 | Exact plaintext payload size S |

Password is encoded UTF-8 exactly as entered (no normalization); creation requires at least 12 Unicode characters and at most 1024 encoded bytes. The AES-256 key is PBKDF2-HMAC-SHA256 with 600000 iterations, 32 output bytes and salt consisting of ASCII `LibreGED archive v1`, a NUL byte, then the 16 header salt bytes. The fixed format identifier determines these KDF parameters; changing them requires a new version.

The payload is divided into 1048576-byte records (last record may be shorter). N = max(1, ceil(S/1048576)), N <= 2^32. For i from 0 to N-1:

- Plaintext length Li = min(1048576, S - i * 1048576).
- Nonce = 8-byte nonce prefix followed by 4-byte i.
- AAD = complete unchanged 40-byte header followed by 4-byte i.
- Record = AES-256-GCM encryption of Li plaintext bytes with the nonce and AAD, followed by its 16-byte authentication tag (the output of `cryptography` AESGCM.encrypt).

The exact file size is 40 + S + 16*N, with no trailing bytes. Empty payloads have one authenticated zero-length record. Record reordering, truncation, appended data and changes to header or ciphertext are rejected. A distinct random salt yields an independent key for each archive. The exact size and outer filename/date are not hidden.

## Restore workflow

Validate header and exact length, derive key, authenticate/decrypt every record into a private temporary file, reject any authentication failure, then validate the ZIP and its internal manifest before extraction into new destinations. The temporary plaintext file is removed after operation; crash remnants and filesystem recovery remain possible. No partial unauthenticated archive is passed to the ZIP reader.

## Scheduling verifier

The profile's `backup-settings.json` optionally contains `password_verifier` with version 1, hex salt (16 random bytes) and hex digest (32 bytes). It uses the same PBKDF2-HMAC-SHA256 iteration count with domain separator `LibreGED password verifier v1` followed by NUL and that independent salt. This value checks unlock attempts only; it is not used as an archive encryption key. The passphrase stays in memory during the running server session and is not included in the config, logs or API response. Never rely on this verifier as a password recovery mechanism. The verifier and ciphertext permit offline password guessing, so use a strong passphrase.
