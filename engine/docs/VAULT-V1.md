# Local vault v1 · operator guide and wire format

Private engineering preview 0.8.0-preview.1. Use synthetic fixtures first.
The owner of the snapshot and its passphrase can recover every mapping and
attachment. Store snapshots outside the release and public source trees.

## Studio

Extract the offline bundle and open index.html in a current Chromium browser.
Select Local vault. The active contract and policy must compile before saving.

1. Encrypt current project with a fresh random passphrase. Optionally include one
   private attachment of up to 4 MiB. Save the .zlv file outside the repository.
   A new project starts with no mappings. Encrypt current project always starts
   a new identity, including after restoring an older project's metadata.
2. Keep the latest SHA-256 receipt independently in trusted storage. Verify
   the saved file against that digest before relying on it. A digest supplied
   together with a replacement snapshot offers no independent freshness check.
3. To store one original, select Add reversible pseudonym, the prior snapshot,
   its passphrase, an allowed namespace such as customer, and the same private
   32-byte release key used by the native transformer. Give explicit consent.
   Save the new file and copy the token shown in the receipt. Verify the updated
   file. Map additional values by selecting that updated snapshot. For large
   batches use native indexing. Studio single-line input cannot preserve a line
   break. Use the native indexer for values containing line breaks.
4. Reveal one original requires the snapshot, passphrase, namespace, exact token
   and a fresh consent check. The displayed value clears after 30 seconds,
   when leaving this pane or hiding the page. Browser scheduling may delay
   timers. Use Clear immediately when finished. The browser receives a single
   selected value from the worker. All entries are decrypted inside the worker.
5. Restore replaces the working contract and policy and clears edit history.
   Recovered metadata stays in the workspace until reset or close. Lock & reset
   discards the entire draft. Extract downloads a separate unencrypted binary.
   Treat downloaded files as private. The application never opens attachments.
6. Rotate uses a new passphrase and new data key. Remove all mappings produces
   a new copy retaining metadata and the attachment. Neither operation changes
   other files. A previous snapshot remains readable with its former credentials.

## Native workflow

Install the requirements from the source checkpoint in an isolated environment.
Use a trusted local machine, trusted working directories and the rebuilt CLI.
The example uses POSIX paths, hidden terminal prompts and a new private directory.
If working with a real release, supply its existing private token key instead
of generating another. Secrets never belong in command arguments.

```sh
python -m pip install -r requirements-release.txt -r requirements-evidence.txt
cargo build --locked --release -p zeroleak-cli
umask 077
mkdir -m 700 ../private-zero
D=../private-zero
Z=target/release/zeroleak
python -m zeroleak_vault keygen --out "$D/token.key"
python -m zeroleak_vault create --planner "$Z" --contract examples/contract.json \
  --policy examples/policy.json --attachment examples/synthetic-scan.jsonl --out "$D/start.zlv"
python -m zeroleak_vault verify --planner "$Z" --vault "$D/start.zlv"
python -m zeroleak_vault rotate --planner "$Z" --vault "$D/start.zlv" --out "$D/current.zlv"
python -m zeroleak_vault extract --planner "$Z" --vault "$D/current.zlv" \
  --allow-plaintext --out "$D/recovered.bin"
```

To run a batch with the example schema, supply a private SOURCE directory
containing customers.parquet and orders.parquet. For an actual release, use
the validated contract, exact release policy, original pre-transform tables
and corresponding token key. Each --field is explicit. Use --format arrow
for Arrow IPC files. The tests build both formats independently in temporary
directories.

```sh
python -m zeroleak_vault index --planner "$Z" --vault "$D/current.zlv" \
  --source "$SOURCE" --format parquet --field customers.customer_id \
  --field orders.customer_id --token-key "$D/token.key" --allow-reversible --out "$D/indexed.zlv"
python -m zeroleak_vault reveal --planner "$Z" --vault "$D/indexed.zlv" \
  --namespace customer --token-file "$D/token.txt" --allow-plaintext --out "$D/one-value.bin"
python -m zeroleak_vault keygen --out "$D/next.key"
python -m zeroleak_vault rekey-tokens --planner "$Z" --vault "$D/indexed.zlv" \
  --token-key "$D/next.key" --allow-reversible --out "$D/remapped.zlv"
python -m zeroleak_vault retire --planner "$Z" --vault "$D/remapped.zlv" --out "$D/retired.zlv"
python -m zeroleak_vault restore --planner "$Z" --vault "$D/retired.zlv" \
  --allow-plaintext --out "$D/restored"
```

The token file contains one exact ASCII token from the transformed table
without a newline. A lookup emits the UTF-8 original into a new private file.
The native commands report only operation, counts, revision, attachment presence
and snapshot digest on success. Keep receipts private. Use --expect-sha256 HEX
on reads to pin the exact snapshot. Hidden prompts are the default. Automation
may use --pass-file and --new-pass-file with exact UTF-8 bytes and no trailing
newline. POSIX secret files must be owned by the user and have no group or other
permissions. Protect Windows files with explicit ACLs. Windows is untested.

The separate Node tool runs with built-in modules and no product imports.

```sh
node scripts/verify-vault.mjs "$D/indexed.zlv" "$D/phrase" "$D/token.key"
```

This interface requires a protected passphrase file. Supplying a token key
additionally recomputes each mapping, requires a nonempty map and detects a
mismatched key. Without a key it checks only envelope, basic shape and mapping
consistency. Its JSON metadata parser does not implement strict duplicate
rejection or replay the Rust planner. Run native verify for project acceptance.
No command verifies that an existing dataset was actually released. Use the
native release verifier and evidence replay for that separate question.

## Binary profile

All offsets are zero-based half-open. Maximum snapshot size is 8 MiB. Unknown
magic, unsupported profiles and zero revisions fail closed. The version fixes
the algorithms and cost so untrusted files cannot request expensive parameters.

| Range | Encoding |
|---|---|
| 0–8 | ASCII ZLVAULT1 |
| 8–24 | Random 128-bit snapshot family identifier |
| 24–28 | Big-endian unsigned revision, 1 through 2^32−1 |
| 28–44 | Random 128-bit salt |
| 44–56 | Random 96-bit wrapping nonce |
| 56–68 | Random 96-bit data nonce |
| 68–116 | Wrapped 32-byte data key and 16-byte authentication tag |
| 116–end | Encrypted JSON payload and 16-byte authentication tag |

Let H be bytes [0,68), W be [68,116). Passwords are exact UTF-8 with no
normalization, minimum 16 Unicode scalar values, maximum 1,024 bytes.
Use randomly generated nonblank passphrases without control characters.
PBKDF2-HMAC-SHA256 with 600,000 iterations and the header salt derives
a 256-bit wrapping key. AES-256-GCM encrypts an independent, random 256-bit
data key using the wrapping nonce. Its associated data is ASCII
`ZeroLeak/vault/v1/wrap`, one zero byte and H concatenated in that order.
AES-256-GCM encrypts the payload with the data key and data nonce, binding
ASCII `ZeroLeak/vault/v1/data`, one zero byte, H and W. Each write generates
fresh salt, nonces and data key. The two implementations read back and
authenticate the output before offering a new snapshot.

The UTF-8 JSON array contains four items in order. The first two are contract
and policy JSON strings, each at most 1 MiB. The third is a list of at most
20,000 [namespace, token, original] triples. Each original is a nonempty
UTF-8 string of at most 4,096 bytes. The final item is null or one canonical
standard Base64 string for a binary attachment up to 4 MiB. Combined serialized
size must fit the snapshot. No filenames, table names or namespaces in the
header. Length, family identity and revision remain visible.

The Rust plan-stdin input is two big-endian u32 length-prefixed byte strings
with no suffix. The native worker sends only authenticated project metadata
through the pipe. The planner never receives credentials, original values,
mapping rows or attachment bytes. The WASM planner receives the same two
documents in memory. Existing Studio editing limits apply to restore.

## Identity and lifecycle

The Phase 3 release key stays outside the vault. The token prefix is zl1_
followed by lowercase hex HMAC-SHA256 over five UTF-8 strings, each preceded
by its unsigned 32-bit big-endian byte length. Ordered strings are
ZeroLeak/token/v1, dataset ID, release ID, namespace and original.
Duplicate originals within a namespace map once. Nulls are skipped. Conflicts
and unsupported rules fail closed. The first insertion trusts the supplied
release key. Subsequent extensions check existing mappings against that key.
A fresh token key changes corresponding values across all related tables.
Re-run transformation, relational verification, analysis and evidence generation
before using those new tokens. Rekeying the vault leaves every existing dataset
and signature unchanged.

A new salt and data key do not revoke old backups. After credential exposure
rotate to an independent passphrase, verify the new snapshot, restrict and
retire prior copies and backups under the owner's retention policy. Rotate the
token key and regenerate dependent releases if that separate key was affected.
No escrow, lost-password recovery, remote revocation, guaranteed erasure,
multi-user authorization or tamper-proof audit log. Revisions may fork.
A separately retained trusted pin is required for reliable snapshot selection.
