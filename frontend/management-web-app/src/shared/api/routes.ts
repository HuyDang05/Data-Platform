/**
 * Every backend route the Layer 5 UI calls, in one place (paths verified against
 * `src/data_platform/layer5/management_gateway/api.py` and `foundation/api/routes/health.py`).
 * Screens map to these in `docs/design/layer5/INTEGRATION.md`.
 */

const V1 = '/api/management/v1';
const enc = encodeURIComponent;

export const routes = {
  // Foundation (public, no identity headers; 503 still carries a HealthObservation body).
  health: '/health',

  // L5-M01 / overview
  dashboard: `${V1}/dashboard`,

  // L5-M02 — Layer 1 source & connector administration
  connectors: `${V1}/connectors`,
  connector: (key: string) => `${V1}/connectors/${enc(key)}`,
  sources: `${V1}/sources`,
  source: (sourceId: string) => `${V1}/sources/${enc(sourceId)}`,
  sourceAction: (sourceId: string, kind: 'validate' | 'discover') => `${V1}/sources/${enc(sourceId)}/actions/${kind}`,
  sourceManifests: (sourceId: string) => `${V1}/sources/${enc(sourceId)}/manifests`,
  manifestHandoff: (manifestId: string) => `${V1}/manifests/${enc(manifestId)}/handoff`,
  layer2ProcessManifest: (manifestId: string) => `${V1}/layer2/manifests/${enc(manifestId)}/actions/process`,
  layer1Runs: `${V1}/runs`,
  layer1Run: (runId: string) => `${V1}/runs/${enc(runId)}`,
  layer1RunCancel: (runId: string) => `${V1}/runs/${enc(runId)}/actions/cancel`,
  layer1RunRetry: (runId: string) => `${V1}/runs/${enc(runId)}/actions/retry`,
  assets: `${V1}/assets`,
  asset: (assetId: string) => `${V1}/assets/${enc(assetId)}`,
  candidates: `${V1}/candidates`,
  candidate: (candidateId: string) => `${V1}/candidates/${enc(candidateId)}`,
  candidateAssetReview: (candidateId: string, assetId: string) => `${V1}/candidates/${enc(candidateId)}/assets/${enc(assetId)}/review`,
  candidateAction: (candidateId: string, action: 'approve' | 'reject' | 'request-changes' | 'publish') => `${V1}/candidates/${enc(candidateId)}/actions/${action}`,

  // L5-M03 — Layer 2 pipeline operations
  layer2Capabilities: `${V1}/layer2/capabilities`,
  layer2Overview: `${V1}/layer2/overview`,
  layer2PlatformHealth: `${V1}/layer2/platform-health`,
  layer2Runs: `${V1}/layer2/runs`,
  layer2Run: (runId: string) => `${V1}/layer2/runs/${enc(runId)}`,
  layer2RunSteps: (runId: string) => `${V1}/layer2/runs/${enc(runId)}/steps`,
  layer2RunAssets: (runId: string) => `${V1}/layer2/runs/${enc(runId)}/assets`,
  layer2RunOutputs: (runId: string) => `${V1}/layer2/runs/${enc(runId)}/outputs`,
  layer2NormalizedSummary: (runId: string, artifactId: string) => `${V1}/layer2/runs/${enc(runId)}/outputs/${enc(artifactId)}/normalized-summary`,
  layer2RunAction: (runId: string, action: 'cancel' | 'retry' | 'restart') => `${V1}/layer2/runs/${enc(runId)}/actions/${action}`,
  layer2RunDelete: (runId: string) => `${V1}/layer2/runs/${enc(runId)}`,

  // L5-M03 — stage gates (M05 → M08)
  entityResolutionReadiness: `${V1}/layer2/entity-resolution/readiness`,
  entityResolutionProgress: `${V1}/layer2/entity-resolution/progress`,
  entityResolutionStart: `${V1}/layer2/entity-resolution/actions/start`,
  semanticReadiness: `${V1}/layer2/semantic-enrichment/readiness`,
  semanticProgress: `${V1}/layer2/semantic-enrichment/progress`,
  semanticStart: `${V1}/layer2/semantic-enrichment/actions/start`,
  chunkingReadiness: `${V1}/layer2/chunking-embedding/readiness`,
  chunkingProgress: `${V1}/layer2/chunking-embedding/progress`,
  chunkingStart: `${V1}/layer2/chunking-embedding/actions/start`,
  chunkingBuildIndex: `${V1}/layer2/chunking-embedding/actions/build-index`,
  qualityReadiness: `${V1}/layer2/quality-review/readiness`,
  qualityStart: `${V1}/layer2/quality-review/actions/start`,

  // L5-M03 — processing outputs
  entityExplorerSummary: `${V1}/layer2/entity-resolution/explorer/summary`,
  entityExplorerEntities: `${V1}/layer2/entity-resolution/explorer/entities`,
  entityExplorerEntity: (entityId: string) => `${V1}/layer2/entity-resolution/explorer/entities/${enc(entityId)}`,
  entityExplorerReviews: `${V1}/layer2/entity-resolution/explorer/reviews`,
  entityReviewDecision: (reviewRequirementId: string) => `${V1}/layer2/entity-resolution/reviews/${enc(reviewRequirementId)}/decision`,
  semanticSummary: `${V1}/layer2/semantic-enrichment/summary`,
  semanticArtifacts: `${V1}/layer2/semantic-enrichment/artifacts`,
  profileSearch: `${V1}/layer2/semantic-enrichment/profiles/search`,
  entityProfile: (entityId: string) => `${V1}/layer2/semantic-enrichment/profiles/entities/${enc(entityId)}`,
  documentProfile: (assetId: string) => `${V1}/layer2/semantic-enrichment/profiles/documents/${enc(assetId)}`,
  chunkingSummary: `${V1}/layer2/chunking-embedding/summary`,
  chunkingDocuments: `${V1}/layer2/chunking-embedding/documents`,
  chunkSet: (chunkSetId: string) => `${V1}/layer2/chunking-embedding/chunk-sets/${enc(chunkSetId)}`,
  chunk: (chunkId: string) => `${V1}/layer2/chunking-embedding/chunks/${enc(chunkId)}`,
  chunkSearch: `${V1}/layer2/chunking-embedding/search`,

  // L5-M05 — quality & review
  qualityReports: `${V1}/layer2/quality-review/reports`,
  qualityReport: (reportId: string) => `${V1}/layer2/quality-review/reports/${enc(reportId)}`,
  qualityDocument: (reportId: string, assetId: string) => `${V1}/layer2/quality-review/reports/${enc(reportId)}/documents/${enc(assetId)}`,
  qualityReviewItems: `${V1}/layer2/quality-review/review-items`,
  qualityReviewItem: (requirementId: string) => `${V1}/layer2/quality-review/review-items/${enc(requirementId)}`,
  qualityReviewDecision: (requirementId: string) => `${V1}/layer2/quality-review/review-items/${enc(requirementId)}/decision`,
  qualityReviewReconcile: (requirementId: string) => `${V1}/layer2/quality-review/review-items/${enc(requirementId)}/reconcile`,

  // L5-M04 — catalog, lineage, Layer 3, Layer 4 (new read routes marked NEW)
  catalogManifests: `${V1}/catalog/manifests`, // NEW: scopes + versions + L2/L3 heads
  qualityManifest: (manifestId: string) => `${V1}/layer2/quality-review/manifests/${enc(manifestId)}`,
  layer3Status: `${V1}/layer3/status`,
  layer3Resync: `${V1}/layer3/resync`,
  layer3Lineage: `${V1}/layer3/lineage`, // NEW: bounded trace over L3-M04
  knowledgeCapabilities: `${V1}/knowledge/capabilities`, // NEW: L4 via gateway
  knowledgeQuery: `${V1}/knowledge/query`, // NEW: L4 via gateway (server principal)

  // L5-M06 / L5-M07
  normalizationPolicies: `${V1}/layer2/normalization/policies`,
  normalizationAssignments: `${V1}/layer2/normalization/assignments`,
  normalizationBaselines: `${V1}/layer2/normalization/schema-baselines`,
  resolutionPolicies: `${V1}/layer2/entity-resolution/policies`,
  resolutionAssignments: `${V1}/layer2/entity-resolution/assignments`,
  resolutionPromotions: `${V1}/layer2/entity-resolution/promotions`,
  resolutionGoldFixtures: `${V1}/layer2/entity-resolution/gold-fixtures`,
  accessPolicies: `${V1}/governance/access-policies`, // NEW: L4-M08 policy file (read only)
  audit: `${V1}/audit`, // EXTENDED: L1 + L2 review decisions + L4 ring, filters + cursor
} as const;
