# Hướng dẫn lấy các biến môi trường (`.env`)

Tài liệu này hướng dẫn chi tiết cách lấy giá trị cho toàn bộ các biến môi trường được khai báo trong `.env.example`.

Để bắt đầu, tạo file `.env` từ file mẫu:

```bash
cp .env.example .env
```

---

## 1. OpenAI (Bắt buộc)

### `OPENAI_API_KEY`
- **Mục đích:** Xác thực với OpenAI API để quản lý Vector Store và upload tài liệu.
- **Cách lấy:**
  1. Đăng nhập [OpenAI Platform](https://platform.openai.com/).
  2. Vào **API keys** (`https://platform.openai.com/api-keys`).
  3. Nhấn **Create new secret key**, đặt tên và sao chép key (bắt đầu bằng `sk-...`).

### `VECTOR_STORE_ID`
- **Mục đích:** ID của OpenAI Vector Store dùng để lưu trữ các bài viết Markdown.
- **Lưu ý:** Bắt buộc khi `ENVIRONMENT=production`. Ở môi trường `development`, nếu để trống, script `upload_to_vector_store.py` sẽ tự động tạo Vector Store mới.
- **Cách lấy:**
  1. Vào [OpenAI Platform](https://platform.openai.com/) -> **Storage** -> **Vector stores**.
  2. Chọn Vector Store hiện có (hoặc tạo mới) và sao chép ID (bắt đầu bằng `vs_...`).

### `ASSISTANT_ID` *(Tùy chọn)*
- **Mục đích:** ID của OpenAI Assistant gắn với Vector Store (nếu sử dụng).
- **Cách lấy:**
  1. Vào [OpenAI Platform](https://platform.openai.com/) -> **Assistants**.
  2. Chọn Assistant của bạn và sao chép ID (bắt đầu bằng `asst_...`).

---

## 2. Zendesk Help Center (Bắt buộc)

### `ZENDESK_API_URL`
- **Mục đích:** Endpoint API trả về danh sách bài viết từ Zendesk Help Center.
- **Cách lấy:**
  - Dùng định dạng chuẩn của Zendesk Help Center API v2:
    ```
    https://<your-zendesk-domain>/api/v2/help_center/<locale>/articles.json
    ```
  - Ví dụ với OptiSigns:
    ```
    https://support.optisigns.com/api/v2/help_center/en-us/articles.json
    ```
  - Bạn có thể mở trực tiếp URL này trên trình duyệt để kiểm tra xem có trả về dữ liệu JSON hợp lệ hay không.

### `ZENDESK_SUPPORT_BASE_URL`
- **Mục đích:** URL gốc của trang Zendesk Support, dùng để chuẩn hóa đường dẫn liên kết trong bài viết.
- **Cách lấy:** Là domain chính trang support của bạn (không có `/` ở cuối), ví dụ:
  ```
  https://support.optisigns.com
  ```

---

## 3. Cấu hình Job & File trạng thái (Tùy chọn)

### `ENVIRONMENT`
- **Mục đích:** Xác định môi trường chạy (`development` hoặc `production`).
- **Giá trị:**
  - `development`: Cho phép tự động tạo `VECTOR_STORE_ID` nếu chưa có.
  - `production`: Bắt buộc phải cấu hình sẵn `VECTOR_STORE_ID`.

### `JOB_LOG_DIR`
- **Mục đích:** Tên thư mục lưu log cục bộ (mặc định `logs`).
- **Lưu ý:** Trong `main.py` hiện tại đường dẫn thư mục log đang mặc định là `logs`.

### `UPLOAD_HISTORY_FILE`
- **Mục đích:** Đường dẫn file JSON lưu hash nội dung các bài viết đã upload để phát hiện bài mới/cập nhật (delta detection).
- **Giá trị mặc định:** `upload_history.json`. Không cần đổi trừ khi muốn lưu ở đường dẫn khác.

### `VECTOR_STORE_MAPPING_FILE`
- **Mục đích:** Đường dẫn file JSON lưu ánh xạ giữa bài viết và `file_id` trên OpenAI Vector Store.
- **Giá trị mặc định:** `vector_store_mapping.json`. Không cần đổi trừ khi muốn lưu ở đường dẫn khác.

---

## 4. DigitalOcean (Tùy chọn — nếu dùng DigitalOcean App Platform & Spaces)

### `DO_API_TOKEN`
- **Mục đích:** Personal Access Token dùng cho `doctl` CLI hoặc DigitalOcean API (hiện không được code Python gọi trực tiếp).
- **Cách lấy:**
  1. Đăng nhập [DigitalOcean Control Panel](https://cloud.digitalocean.com/).
  2. Vào **API** -> **Tokens/Keys** -> **Generate New Token**.
  3. Đặt tên, chọn quyền (Read/Write), nhấn **Generate Token** và sao chép token.

### `DO_SPACES_KEY` & `DO_SPACES_SECRET`
- **Mục đích:** Access Key và Secret Key để `main.py` đọc/ghi file trạng thái (`upload_history.json`, `vector_store_mapping.json`) và upload log lên DigitalOcean Spaces.
- **Cách lấy:**
  1. Vào **DigitalOcean Control Panel** -> **Spaces Object Storage** -> **Access Keys**.
  2. Nhấn **Generate New Key**, đặt tên và nhấn **Create Access Key**.
  3. Sao chép **Key** (`DO_SPACES_KEY`) và **Secret** (`DO_SPACES_SECRET` — chỉ hiển thị một lần).

### `DO_SPACES_BUCKET` & `DO_SPACES_REGION` & `DO_ENDPOINT_URL`
- **Mục đích:** Tên Spaces Bucket, Region chứa bucket, và Endpoint URL tùy chọn.
- **Cách lấy:**
  1. Vào **Spaces Object Storage** -> chọn hoặc tạo mới một Bucket.
  2. Tên bucket là `DO_SPACES_BUCKET`.
  3. Region nằm ngay trong URL của bucket (ví dụ `nyc3`, `sgp1`, `fra1`, `ams3`, `sfo3`) -> điền vào `DO_SPACES_REGION`.
  4. `DO_ENDPOINT_URL` (tùy chọn): mặc định code sẽ tự ghép `https://<DO_SPACES_REGION>.digitaloceanspaces.com`, chỉ cần đặt nếu muốn override endpoint.

---

## 5. Cloudflare R2 (Tùy chọn — thay thế cho DigitalOcean Spaces)

Cloudflare R2 hỗ trợ chuẩn **S3-compatible API**, có thể dùng với thư viện `boto3` tương tự DigitalOcean Spaces.

### `R2_ACCOUNT_ID`
- **Mục đích:** ID tài khoản Cloudflare dùng để tạo endpoint kết nối R2.
- **Cách lấy:**
  1. Đăng nhập [Cloudflare Dashboard](https://dash.cloudflare.com/).
  2. Vào **R2 Object Storage** ở menu bên trái.
  3. Nhìn ở cột bên phải mục **Account Details** -> sao chép **Account ID** (hoặc lấy chuỗi hex ngay sau `dash.cloudflare.com/` trên thanh địa chỉ trình duyệt).

### `R2_BUCKET`
- **Mục đích:** Tên R2 Bucket dùng để lưu log và file trạng thái.
- **Cách lấy:**
  1. Trong **R2 Object Storage**, nhấn **Create bucket**.
  2. Đặt tên bucket (ví dụ `support-docs-logs`) -> đây chính là giá trị `R2_BUCKET`.

### `R2_ACCESS_KEY_ID` & `R2_SECRET_ACCESS_KEY`
- **Mục đích:** Cặp khóa xác thực S3 API để truy cập R2 từ `boto3`.
- **Cách lấy:**
  1. Trong **R2 Object Storage**, nhấn **Manage R2 API Tokens** (bên phải màn hình).
  2. Nhấn **Create API Token**.
  3. Đặt tên token, ở mục **Permissions** chọn **Object Read & Write**.
  4. (Khuyên dùng) Ở mục **Specify bucket(s)**, chọn **Apply to specific buckets only** và chọn bucket vừa tạo.
  5. Nhấn **Create API Token**.
  6. Sao chép **Access Key ID** (`R2_ACCESS_KEY_ID`) và **Secret Access Key** (`R2_SECRET_ACCESS_KEY`). *(Secret chỉ hiển thị một lần).*

### `R2_ENDPOINT_URL`
- **Mục đích:** Endpoint S3 API của Cloudflare R2.
- **Cách lấy:**
  - Định dạng chuẩn:
    ```
    https://<R2_ACCOUNT_ID>.r2.cloudflarestorage.com
    ```
  - Bạn cũng có thể kiểm tra chính xác bằng cách vào Bucket -> tab **Settings** -> mục **S3 API**.

### `R2_REGION`
- **Mục đích:** Region truyền vào `boto3.client`.
- **Giá trị:** Đặt là `auto` (Cloudflare R2 yêu cầu `auto` hoặc `us-east-1` khi dùng với SDK S3; khuyên dùng `auto`).

---

## 6. Cách lấy link 2 logs (`Daily Log`, `Last Run Log`) sau khi chạy

Sau khi `main.py` chạy xong, hệ thống sẽ tự động upload `last_run.log` và `daily.log` lên object storage và in trực tiếp 2 **signed URL** (hạn dùng 7 ngày) ra stdout/log:

- **Cách 1: Lấy trực tiếp từ log khi chạy**
  - **Chạy local:** Xem output trên terminal sau khi chạy `python main.py` (tìm dòng `Daily log (S3): ...` và link `last_run.log` tương ứng).
  - **Chạy trên DigitalOcean App Platform:**
    - Dùng CLI:
      ```bash
      doctl apps logs --app-id <APP_ID> --follow
      ```
    - Hoặc vào **DigitalOcean Control Panel** -> chọn App -> tab **Runtime Logs** để copy 2 link từ output.

- **Cách 2: Lấy trực tiếp trên Object Storage Dashboard**
  - Vào **DigitalOcean Spaces** hoặc **Cloudflare R2** -> chọn bucket đã cấu hình (`DO_SPACES_BUCKET` hoặc `R2_BUCKET`).
  - Tìm 2 file `last_run.log` và `daily.log` ở thư mục gốc của bucket để xem hoặc tải về trực tiếp.


