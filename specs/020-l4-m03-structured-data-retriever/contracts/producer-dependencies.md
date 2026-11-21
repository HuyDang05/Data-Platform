# L4-M03 producer dependency decision

**Status**: DRAFT / executable capability BLOCKED
**Baseline**: `d6b22672ce6507909dcd849433b5f59c9a441020`

M03 does not change another module's contract. The owning producers must accept and version these
requirements before real structured execution is enabled:

| Dependency | Owner | HEAD gap | Required acceptance |
| --- | --- | --- | --- |
| Tagged structured directive | L4-M02 | `RetrievalStepV1` lacks the six query-family parameters | Versioned `StructuredQueryDirectiveV1`; no M03 inference |
| Full CURRENT binding | L4-M02/L3-M04 | `PlanBindingV1` drops `projection_version` | Exact manifest/receipt/projection retained end-to-end |
| Authorization obligations | L4-M08/L3-M01 | L3 context drops policy checksum and row/field/source/classification obligations | Lossless mapping or explicit unsupported decision |
| Producer prefilter | L3-M01 | body filters run after a 501-row read; field/classification/row absent | `PRE_LIMIT_PAGE` contract plus >501 and denied-first tests |
| Receipt/projection proof | L3-M01/L3-M04 | item response does not echo receipt/projection; receipt comparison is unproven | Consumer test rejects tampered receipt/projection |
| Cursor ownership | L3-M01 or L4-M01/M08 | current cursor omits policy/principal/purpose | Versioned fully bound cursor; until then cursor disabled |
| GET_ENTITY flags | L3-M01 | include flags do not visibly return members/relations | Exact call-count/item-kind semantics |
| Relation direction | L3-M01 | response preserves endpoints but no direction field | Accepted derivation/metadata contract |
| Page ordering | L3-M01 | stable global pagination contract absent | Published order/cursor guarantee |
| Safe error envelope | shared contracts/M01/M03 | owner grammar not accepted | `L4-M03-*` V1 consumer decision |

Fail-closed defaults: zero L3 calls for missing/lossy authority or mandatory capability gaps;
cursor disabled; no broad fetch/post-filter; no fallback snapshot; no compatibility shim/private
import. Local fixture passes remain `local candidate`; L4-CP02 remains BLOCKED.
