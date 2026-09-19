# Customer 360

Mục tiêu Customer 360 là thống nhất hồ sơ khách hàng cho hỗ trợ và đổi trả.

## Quan hệ nghiệp vụ

- Bảng `customers` lưu hồ sơ khách.
- Bảng `orders` lưu đơn hàng.
- Bảng `returns` lưu yêu cầu đổi trả, liên kết `public.returns`.
- Khiếu nại (complaint) bám theo return và customer.

## Hỗ trợ khách hàng

Mô tả nghiệp vụ hỗ trợ khách hàng: tiếp nhận, tra cứu customers/orders/returns, và hoàn tất đổi trả.

## References

- `public.customers`
- `public.orders`
- `public.returns`
- `ERP_DB.public.tbl_24` không thuộc Customer 360 cốt lõi.
