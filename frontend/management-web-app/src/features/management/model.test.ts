import {describe, expect, it} from 'vitest';
import {canCreateSource, connectorSchema, filterConnectors, type ConnectorDefinition} from './model';

const connector: ConnectorDefinition = {
  key: 'mongodb', name_en: 'MongoDB', provider: 'MongoDB Inc.', project_scope: 'THESIS_CORE',
  runtime_status: 'NOT_IMPLEMENTED', native_category: 'NOSQL_DATABASE',
  native_capabilities: ['DATABASE'], accepted_data_kinds: ['NOSQL'], adapter_available: false,
  config_schema_version: null, icon_ref: 'connector:mongodb', documentation_summary: 'MongoDB connector.',
  allowed_actions: ['VIEW'], disabled_reason: 'Chưa có bằng chứng conformance.',
};

describe('connector model', () => {
  it('validates generated-contract data and denies create unless explicitly allowed', () => {
    expect(connectorSchema.parse(connector)).toEqual(connector);
    expect(canCreateSource(connector)).toBe(false);
    expect(canCreateSource({...connector, runtime_status: 'AVAILABLE', adapter_available: true, allowed_actions: ['VIEW', 'CREATE_SOURCE']})).toBe(true);
  });

  it('filters by all supported dimensions without changing data', () => {
    const other = {...connector, key: 's3-compatible', name_en: 'S3', provider: 'AWS', native_category: 'OBJECT_STORAGE' as const, accepted_data_kinds: ['UNSTRUCTURED_FILE' as const]};
    expect(filterConnectors([connector, other], {provider: 'AWS'})).toEqual([other]);
    expect(filterConnectors([connector, other], {dataKind: 'NOSQL', scope: 'THESIS_CORE'})).toEqual([connector]);
  });
});
