# UEBA Benchmark: Windows Security Event Log (4624 / 4625)

Khung xử lý dữ liệu và đánh giá mô hình phát hiện bất thường hành vi người dùng (UEBA) trên log đăng nhập Windows (`EventID 4624` thành công và `EventID 4625` thất bại) từ bộ dữ liệu LANL: **lấy dữ liệu LANL → chuyển interim → làm sạch → trích xuất đặc trưng → chia tập theo thời gian & chạy thử 1 mô hình mặc định (`isolation_forest`)**.

## 1. Cấu trúc thư mục

```text
ueba-benchmark/
├── main.py                 # Điều phối pipeline theo từng stage hoặc chạy trọn gói (--stage all)
├── requirements.txt        # Thư viện Python cho pip
├── pyproject.toml          # Khai báo package src (pip install -e .)
├── configs/                # Đường dẫn dữ liệu, schema 41 đặc trưng, tham số mô hình, ngưỡng baseline
├── data/                   # Không nằm trong Git
│   ├── raw/                # Log gốc LANL (wls_day-XX.bz2)
│   ├── interim/            # Log 4624/4625 tách theo ngày (.parquet, 21 cột)
│   ├── cleaned/            # Log đã làm sạch & khử trùng (.parquet, 11 cột)
│   ├── features/           # Ma trận đặc trưng thô (tài khoản × ngày)
│   └── processed/          # Ma trận đặc trưng đã chuẩn hoá, sẵn sàng đưa vào mô hình
├── src/
│   ├── data/               # raw -> interim (raw_to_interim.py), kiểm tra (validate_interim.py), làm sạch (cleaner.py)
│   ├── features/           # Trích xuất 41 đặc trưng hành vi & lịch sử 7 ngày (Polars), tiền xử lý
│   ├── models/             # Isolation Forest (mặc định), LOF, One-Class SVM trên giao diện PyOD
│   ├── baselines/          # z-score, luật ngưỡng, ngẫu nhiên (chỉ chạy khi gọi --stage baselines)
│   └── evaluation/         # Chia train/test theo thời gian, chỉ số đánh giá label-free & label-aware
├── scripts/                # Script bổ trợ (chuyển đổi raw, kiểm tra interim, chẩn đoán, biểu đồ...)
├── experiments/            # Kết quả đánh giá, bảng điểm và mô hình đã lưu
├── docs/                   # Tài liệu kỹ thuật và từ điển dữ liệu
├── reports/                # Báo cáo theo tuần
└── tests/                  # Kiểm thử pytest
```

## 2. Nguồn dữ liệu đầu vào

Dữ liệu sử dụng là log máy chủ Windows (`wls_day-XX.bz2`) thuộc bộ **LANL Unified Host and Network Data Set**: <https://csr.lanl.gov/data/2017/>.

Có **2 cách** đưa dữ liệu vào dự án trước khi chạy pipeline:

1. **Bắt đầu từ log gốc LANL (`data/raw/`):**
   Tải các file `wls_day-01.bz2`, `wls_day-02.bz2`, ... từ trang LANL đặt vào `data/raw/`. Khi chạy `main.py --stage all` (hoặc `--stage raw-to-interim`), hệ thống tự động lọc `EventID 4624` và `4625`, áp schema 21 cột và ghi ra `data/interim/`.
2. **Bắt đầu từ gói `data/interim/` đã tách sẵn (ví dụ gói 5 ngày nhẹ để thử nghiệm):**
   Giải nén trực tiếp vào thư mục gốc `ueba-benchmark/` sao cho có các file:
   - `data/interim/event_4624/event_4624_day-01.parquet` ...
   - `data/interim/event_4625/event_4625_day-01.parquet` ...

Kiểm tra nhanh tính toàn vẹn của `data/interim/`:

```bash
python scripts/validate_interim.py --mode fast
```

## 3. Cài đặt môi trường

```bash
git clone https://github.com/lamvu0607-creator/ueba-benchmark.git
cd ueba-benchmark
```

### Tạo virtualenv và cài thư viện

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
```

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

> **Lưu ý về `hnswlib`:** Mô hình mặc định `isolation_forest` **không cần** `hnswlib` hay trình biên dịch C++. Chỉ khi muốn chạy thêm `local_outlier_factor` (`--models local_outlier_factor`), hãy cài thêm `pip install chroma-hnswlib` (Windows) hoặc `pip install hnswlib` (Linux/macOS).

Kiểm tra cài đặt bằng test:

```bash
python -m pytest tests -q
```

## 4. Luồng xử lý & lệnh chạy

```mermaid
flowchart TD
    R["data/raw/<br/>wls_day-XX.bz2 (LANL)"] -->|"raw-to-interim<br/>(lọc 4624/4625, 21 cột)"| I["data/interim/<br/>event_4624 & event_4625"]
    I -->|"clean<br/>(src/data/cleaner.py)"| C["data/cleaned/<br/>cleaned_day-XX.parquet (11 cột)"]
    C -->|"features<br/>(Polars + lịch sử 7 ngày)"| F["data/features/ & data/processed/<br/>41 đặc trưng cốt lõi"]
    F -->|"benchmark<br/>(tự chia train/test theo ngày)"| M["experiments/results/<br/>Isolation Forest + bảng đánh giá"]
```

### 4.1 Chạy toàn bộ pipeline bằng 1 lệnh

```bash
python main.py --stage all
```

Lệnh này tự động thực hiện lần lượt:
1. **Chuyển `raw → interim`** (nếu chưa có `data/interim/` và đang có file `.bz2` trong `data/raw/`).
2. **Làm sạch (`clean`):** chạy `src/data/cleaner.py` cho toàn bộ các ngày hiện có trong `data/interim/`, gồm 5 bước:
   - Giữ lại 11 cột thiết yếu (loại bỏ `Subject*`, `Process*`, `Status` có tỷ lệ khuyết >92%).
   - Loại bỏ dòng có `UserName` rỗng / null.
   - Chuẩn hoá `DomainName` về lowercase và điền `"Unknown"` cho `DomainName`, `LogonID`, `Source` bị khuyết.
   - Điền khuyết `LogonTypeDescription` theo bảng ánh xạ chuẩn Microsoft từ `LogonType`.
   - Hiệu chỉnh lệch giờ mùa hè (DST `-3600s` từ ngày 42) và loại bỏ bản ghi trùng lặp hoàn toàn.
3. **Trích xuất đặc trưng (`features`):** đọc từ `data/cleaned/`, tổng hợp ma trận `Tài khoản × Ngày` gồm **41 đặc trưng** (`configs/feature_schema.yaml`) và chuẩn hoá ra `data/processed/feature_matrix_processed.parquet`.
4. **Đánh giá & chạy thử 1 model (`benchmark`):** tự động chia `train` / `test` theo ranh giới ngày với tỷ lệ mặc định 70% / 30% (`evaluation.split_day: null`, `test_split_ratio: 0.30` trong `configs/system_config.yaml` — chạy được ngay trên 5 ngày, 30 ngày hay 60 ngày), huấn luyện và chấm điểm mô hình mặc định **`isolation_forest`** theo phân khúc `Machine` và `User`.

Kết quả được ghi vào:
- `experiments/results/benchmark_summary.csv`
- `experiments/results/anomaly_scores.parquet`
- `experiments/results/split_info.json` và `run_manifest.json`
- `experiments/models/` (pipeline `.joblib` đã fit)

### 4.2 Chạy từng chặng riêng lẻ

```bash
# 0. (Nếu có log gốc .bz2) Chuyển raw -> interim
python main.py --stage raw-to-interim

# 1. Làm sạch toàn bộ số ngày hiện có (hoặc giới hạn bằng --start-day / --end-day)
python main.py --stage clean

# 2. Trích xuất và chuẩn hoá đặc trưng (ưu tiên đọc từ data/cleaned/)
python main.py --stage features

# 3. Chạy đánh giá với mô hình mặc định (isolation_forest)
python main.py --stage benchmark
```

Các tuỳ chọn hữu ích khác:
- Giới hạn khoảng ngày xử lý: `--start-day 1 --end-day 5`
- Ghi đè file `interim`/`cleaned` đã có: `--overwrite`
- Chỉ định mốc chia train/test thủ công (ví dụ trên bộ 5 ngày: train ngày 1–3, test ngày 4–5): `--split-day 3`
- Chạy một mô hình khác hoặc nhiều mô hình: `--models one_class_svm` hoặc `--models isolation_forest one_class_svm`
- Bỏ qua bước làm sạch và đọc thẳng `data/interim/`: thêm `--interim-only` ở stage `features`
- Chạy thêm các baseline so sánh (z-score, luật ECDF, ngẫu nhiên): `python main.py --stage baselines`
- Vẽ biểu đồ từ kết quả đã lưu: `python main.py --stage plots`
