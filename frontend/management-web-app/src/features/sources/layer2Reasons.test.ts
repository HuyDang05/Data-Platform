import {describe, expect, it} from 'vitest';
import {layer2ReasonMessage} from './layer2Reasons';

describe('Layer 2 reason localization', () => {
  it('renders planned ingestion and OCR states without claiming success', () => {
    expect(layer2ReasonMessage('L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED')).toContain('chưa được hỗ trợ');
    expect(layer2ReasonMessage('L2-M03-OCR-NOT-AVAILABLE')).toContain('chưa được hỗ trợ');
    expect(layer2ReasonMessage('UNKNOWN')).toBeNull();
  });
});
