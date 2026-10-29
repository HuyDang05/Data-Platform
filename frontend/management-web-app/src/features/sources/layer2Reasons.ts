const layer2ReasonMessages: Record<string, string> = {
  'L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED': 'Kiểu nguồn dữ liệu này chưa được hỗ trợ xử lý trong phiên bản hiện tại và sẽ được phát triển trong tương lai.',
  'L2-M03-OCR-NOT-AVAILABLE': 'Định dạng/nhánh xử lý này chưa được hỗ trợ trong phiên bản hiện tại.',
};

export function layer2ReasonMessage(reasonCode: string | null | undefined): string | null {
  if (!reasonCode) return null;
  return layer2ReasonMessages[reasonCode] ?? null;
}
