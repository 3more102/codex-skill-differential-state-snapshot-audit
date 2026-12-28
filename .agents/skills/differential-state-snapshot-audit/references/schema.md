# Strict finite state transition evidence

One UTF-8 JSON object. Required exact top-level fields:
* `schema_version`: integer 1.
* `before`, `after`: flat objects, each at most 2048 fields. Field identifiers are ASCII 1–96 chars, beginning with a letter and continuing with letters, digits, underscore, dot, colon or hyphen. Names are opaque (no dotted path interpretation).
* `allowed_changed_fields`, `required_changed_fields`, `invariant_fields`: arrays of at most 2048 distinct valid field identifiers. Empty arrays are legal and explicit.
* Optional `claims`: object with optional fields listed below, no unknown fields.

Snapshot values are exactly JSON null, Boolean, integer (at most 16 decimal digits plus possible minus), or string of at most 4096 Unicode scalar characters (reject isolated surrogate code points). No floats, numeric coercion, arrays or nested objects. Null differs from absent; Boolean differs from integer even for true/1 or false/0; string equality is exact, no normalization. Both maps may be empty; all state is explicitly finite. Duplicate JSON keys, malformed UTF-8, nonstandard constants, unknown fields, type errors, list duplicates are INVALID.

Required changes must be a subset of allowed changes; invariant fields must be disjoint from allowed changes. Contradictory declarations are INVALID, not evidence failures. Allowed names may be absent in both maps; required names absent in both fail by not changing. Invariant names must appear in both snapshots with identical typed values; missing in either or both FAIL. Any addition, removal or exact typed modification is a change.

Computed sorted output lists:
* `added_fields`: after-only.
* `removed_fields`: before-only.
* `modified_fields`: present both but different typed value.
* `unchanged_fields`: present both, equal typed value.
* `changed_fields`: union of added, removed, modified.
* `unauthorized_changes`: changed minus allowed.
* `missing_required_changes`: required minus changed.
* `invariant_violations`: list of objects `{"field":name,"reason":reason}`, one per invalid invariant, sorted by field. Reasons `missing_both`, `missing_before`, `missing_after`, `changed`.

Claims fields are optional individually: `added_fields`, `removed_fields`, `modified_fields`, `unchanged_fields`, `changed_fields`. Each is an explicit list of distinct valid identifiers, max 4096. Claims are compared as sets, not order; no inferred claims. A missing claim object/field -> REVIEW unless another FAIL. A contradicted claim -> FAIL; report `contradictions` list with `field`, sorted `claimed`, sorted `observed`, in fixed field order. Output missing list `missing_claims` in that same fixed order. PASS if all constraints met and every claim correct; FAIL for any unauthorized, missing required, invariant or contradiction; otherwise REVIEW.
Output top includes `schema_version`, `status`, all five computed sorted lists, unauthorized/missing/invariant diagnostics, missing_claims, contradictions. Exit 0 PASS, 1 FAIL, 2 REVIEW, 3 INVALID (status and error only; no partial reports).
Input max 1 MiB. POSIX-only regular-file read: no-follow/nonblocking open, compare pre-open/fd-open/post-read/final path device/inode/mode/size/mtime/ctime, reject detected changes and oversize. Parent directory symlink not forbidden. Not a cryptographic snapshot or malicious filesystem guarantee. No network/output writes, arbitrary execution or inference. Typed state comparisons are exact.
