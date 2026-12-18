# UEBA Benchmark: Windows Security Event Log (4624 / 4625)

Khung xử lý dữ liệu và đánh giá mô hình phát hiện bất thường hành vi người dùng (UEBA) trên **30 ngày (`day-01` → `day-30`)** log đăng nhập Windows (`EventID 4624` thành công và `EventID 4625` thất bại) từ bộ dữ liệu LANL: **lấy dữ liệu LANL → chuyển interim → làm sạch → trích xuất 41 đặc trưng → chia tập theo thời gian (`train 1–21 / test 22–30`) & chạy thử 1 mô hình mặc định (`isolation_forest`)**.

## 1. Cấu trúc thư mục

```text
ueba-benchmark/
├── main.py                 # Điều phối pipeline theo từng stage hoặc chạy trọn gói (--stage all)
├── requirements.txt        # Thư viện Python cho pip
├── pyproject.toml          # Khai báo package src (pip install -e .)
├── configs/                # 4 file cấu hình: system_config.yaml, feature_schema.yaml, model_params.yaml, baselines.yaml
├── data/                   # Không nằm trong Git
│   ├── raw/                # Log gốc LANL (wls_day-01.bz2 -> wls_day-30.bz2)
│   ├── interim/            # Log 4624/4625 tách theo ngày (.parquet, 21 cột, tối đa 30 ngày)
│   ├── cleaned/            # Log đã làm sạch & khử trùng (.parquet, 11 cột)
│   ├── features/           # Ma trận đặc trưng thô (tài khoản × ngày)
│   └── processed/          # Ma trận đặc trưng đã chuẩn hoá, sẵn sàng đưa vào mô hình
├── src/
│   ├── data/               # raw -> interim (raw_to_interim.py), kiểm tra (validate_interim.py), làm sạch (cleaner.py)
│   ├── features/           # Trích xuất 41 đặc trưng hành vi & lịch sử 7 ngày (Polars), tiền xử lý
│   ├── models/             # Isolation Forest (mặc định), LOF, One-Class SVM trên giao diện PyOD
│   ├── baselines/          # z-score, luật ECDF, ngẫu nhiên (chỉ chạy khi gọi --stage baselines)
│   └── evaluation/         # Chia train/test theo thời gian, chỉ số đánh giá, biểu đồ & manifest
├── scripts/                # Script bổ trợ (chuyển đổi raw, kiểm tra interim, chẩn đoán, biểu đồ)
├── experiments/            # Kết quả đánh giá, bảng điểm và mô hình đã lưu
├── docs/                   # Tài liệu kỹ thuật cốt lõi (từ điển dữ liệu, đặc trưng, pipeline)
├── notebooks/              # Notebook khảo sát dữ liệu LANL
└── tests/                  # Kiểm thử pytest
```

## 2. Nguồn dữ liệu đầu vào (30 ngày)

Dữ liệu sử dụng là log máy chủ Windows (`wls_day-01.bz2` đến `wls_day-30.bz2`) thuộc bộ **LANL Unified Host and Network Data Set**: <https://csr.lanl.gov/data/2017/>.

Có **2 cách** đưa dữ liệu vào dự án trước khi chạy pipeline:

1. **Bắt đầu từ log gốc LANL (`data/raw/`):**
   Tải tối đa 30 ngày `wls_day-01.bz2` → `wls_day-30.bz2` từ trang LANL đặt vào `data/raw/`. Khi chạy `main.py --stage all` (hoặc `--stage raw-to-interim`), hệ thống tự động lọc `EventID 4624` và `4625` trong phạm vi ngày 1–30, áp schema 21 cột và ghi ra `data/interim/`.
2. **Bắt đầu từ gói `data/interim/` đã tách sẵn:**
   Giải nén trực tiếp vào thư mục gốc `ueba-benchmark/` sao cho có tối đa 60 file Parquet cho 30 ngày:
   - `data/interim/event_4624/event_4624_day-01.parquet` → `day-30.parquet`
   - `data/interim/event_4625/event_4625_day-01.parquet` → `day-30.parquet`
   *(Cũng hỗ trợ chạy thử trên tập con nhỏ hơn như 5 ngày `day-01` → `day-05`.)*

Kiểm tra nhanh tính toàn vẹn của `data/interim/`:

```bash
python scripts/validate_interim.py --mode fast
```

## 3. Cài đặt môi trường

```bash
git clone https://github.com/Hy3b/ueba-benchmark.git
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
    R["data/raw/<br/>wls_day-01..30.bz2 (LANL)"] -->|"raw-to-interim<br/>(lọc 4624/4625, 21 cột)"| I["data/interim/<br/>event_4624 & event_4625 (day-01..30)"]
    I -->|"clean<br/>(src/data/cleaner.py)"| C["data/cleaned/<br/>cleaned_day-01..30.parquet (11 cột)"]
    C -->|"features<br/>(Polars + lịch sử 7 ngày)"| F["data/features/ & data/processed/<br/>41 đặc trưng cốt lõi"]
    F -->|"benchmark<br/>(train 1–21 / test 22–30)"| M["experiments/results/<br/>Isolation Forest + bảng đánh giá"]
```

### 4.1 Chạy toàn bộ pipeline bằng 1 lệnh

```bash
python main.py --stage all
```

`configs/system_config.yaml` thiết lập mặc định phạm vi `data.start_day: 1`, `data.end_day: 30` (tự giới hạn tối đa ở 30 ngày kể cả khi trong thư mục có nhiều hơn 30 file). Lệnh trên tự động thực hiện lần lượt:
1. **Chuyển `raw → interim`** cho ngày 1–30 (nếu chưa có `data/interim/` và đang có file `.bz2` trong `data/raw/`).
2. **Làm sạch (`clean`):** chạy `src/data/cleaner.py` trong phạm vi ngày 1–30, gồm 5 bước:
   - Giữ lại 11 cột thiết yếu (loại bỏ `Subject*`, `Process*`, `Status` có tỷ lệ khuyết >92%).
   - Loại bỏ dòng có `UserName` rỗng / null.
   - Chuẩn hoá `DomainName` về lowercase và điền `"Unknown"` cho `DomainName`, `LogonID`, `Source` bị khuyết.
   - Điền khuyết `LogonTypeDescription` theo bảng ánh xạ chuẩn Microsoft từ `LogonType`.
   - Loại bỏ bản ghi trùng lặp hoàn toàn (bước hiệu chỉnh DST `-3600s` chỉ áp dụng từ ngày 42 trở đi nên trong phạm vi 30 ngày không kích hoạt).
3. **Trích xuất đặc trưng (`features`):** đọc từ `data/cleaned/`, tổng hợp ma trận `Tài khoản × Ngày` gồm **41 đặc trưng** (`configs/feature_schema.yaml`) và chuẩn hoá ra `data/processed/feature_matrix_processed.parquet`.
4. **Đánh giá & chạy thử 1 model (`benchmark`):** tự động chia `train` / `test` theo ranh giới ngày với tỷ lệ mặc định 70% / 30% (`evaluation.split_day: null`, `test_split_ratio: 0.30` — trên bộ chuẩn 30 ngày tương ứng **train ngày 1–21, test ngày 22–30**; vẫn tự thích ứng nếu chạy ít ngày hơn như 5 ngày), huấn luyện và chấm điểm mô hình mặc định **`isolation_forest`** theo phân khúc `Machine` và `User`.

Kết quả được ghi vào:
- `experiments/results/benchmark_summary.csv`
- `experiments/results/anomaly_scores.parquet`
- `experiments/results/split_info.json` và `run_manifest.json`
- `experiments/models/` (pipeline `.joblib` đã fit)

### 4.2 Chạy từng chặng riêng lẻ

```bash
# 0. (Nếu có log gốc .bz2) Chuyển raw -> interim (mặc định day 1..30)
python main.py --stage raw-to-interim

# 1. Làm sạch dữ liệu (mặc định day 1..30, hoặc giới hạn bằng --start-day / --end-day)
python main.py --stage clean

# 2. Trích xuất và chuẩn hoá đặc trưng (ưu tiên đọc từ data/cleaned/)
python main.py --stage features

# 3. Chạy đánh giá với mô hình mặc định (isolation_forest)
python main.py --stage benchmark
```

Các tuỳ chọn hữu ích khác:
- Giới hạn khoảng ngày xử lý (ví dụ chạy thử 5 ngày): `--start-day 1 --end-day 5`
- Ghi đè file `interim`/`cleaned` đã có: `--overwrite`
- Chỉ định mốc chia train/test thủ công (ví dụ trên bộ 30 ngày: `--split-day 21`; trên bộ 5 ngày: `--split-day 3`): `--split-day 21`
- Chạy một mô hình khác hoặc nhiều mô hình: `--models one_class_svm` hoặc `--models isolation_forest one_class_svm`
- Bỏ qua bước làm sạch và đọc thẳng `data/interim/`: thêm `--interim-only` ở stage `features`
- Chạy thêm các baseline so sánh (z-score, luật ECDF, ngẫu nhiên): `python main.py --stage baselines`
- Vẽ biểu đồ từ kết quả đã lưu: `python main.py --stage plots`

## 5. Tài liệu kỹ thuật (`docs/`)

| Tài liệu | Nội dung chính |
|---|---|
| [docs/project_structure.md](docs/project_structure.md) | Kiến trúc thư mục và luồng dữ liệu 30 ngày của dự án |
| [docs/data_dictionary.md](docs/data_dictionary.md) | Từ điển 21 trường dữ liệu LANL Windows Event Logs (`4624`/`4625`) |
| [docs/feature_dictionary.md](docs/feature_dictionary.md) | Từ điển 41 đặc trưng cốt lõi tài khoản × ngày (schema `v4.1`) |
| [docs/pipeline_cleaning_and_processing.md](docs/pipeline_cleaning_and_processing.md) | Tài liệu triển khai pipeline làm sạch (`cleaner.py`), trích xuất đặc trưng & đánh giá |
| [docs/feature_engineering/feature_correlation_review.md](docs/feature_engineering/feature_correlation_review.md) | Phân tích tương quan đặc trưng (kèm biểu đồ tại [figures/](docs/feature_engineering/figures/) & bảng tại [tables/](docs/feature_engineering/tables/)) |
