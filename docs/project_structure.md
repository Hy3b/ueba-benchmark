# Kiến trúc & Cấu trúc Dự án UEBA (30 ngày LANL)

Tài liệu này mô tả tổ chức thư mục và vai trò kỹ thuật của từng thành phần trong nhánh fork tinh gọn, tập trung vào luồng xử lý dữ liệu LANL 30 ngày (`day-01` → `day-30`), đánh giá theo thời gian và chạy thử 1 mô hình mặc định (`isolation_forest`).

## 1. Sơ đồ cây thư mục

```text
ueba-benchmark/
├── main.py                              # Điểm điều phối CLI cho toàn bộ pipeline
├── pyproject.toml                       # Khai báo package Python (`src`)
├── requirements.txt                     # Danh sách thư viện phụ thuộc
├── README.md                            # Hướng dẫn cài đặt, tải dữ liệu LANL và chạy pipeline
│
├── configs/
│   ├── system_config.yaml               # Đường dẫn, phạm vi 30 ngày (`data`), schema phân loại, chia tập
│   ├── feature_schema.yaml              # Hợp đồng 41 đặc trưng cốt lõi (schema v4.1)
│   ├── model_params.yaml                # Tham số Isolation Forest (mặc định), LOF, OCSVM, phân khúc
│   └── baselines.yaml                   # Cấu hình các baseline so sánh (--stage baselines)
│
├── data/                                # Thư mục dữ liệu (bị ignore khỏi Git, giữ cấu trúc qua .gitkeep)
│   ├── raw/                             # Log gốc LANL (wls_day-01.bz2 -> wls_day-30.bz2)
│   ├── interim/                         # Log 4624/4625 tách theo ngày (.parquet, 21 cột)
│   ├── cleaned/                         # Log đã làm sạch & khử trùng (.parquet, 11 cột)
│   ├── features/                        # Ma trận đặc trưng thô (`raw/feature_matrix_raw.parquet`)
│   └── processed/                       # Ma trận đã chuẩn hoá (`feature_matrix_processed.parquet`)
│
├── src/
│   ├── data/
│   │   ├── raw_to_interim.py            # Chuyển .bz2 -> Parquet (Event 4624 & 4625, tối đa 30 ngày)
│   │   ├── validate_interim.py          # Kiểm định schema, chất lượng và đối soát raw vs interim
│   │   ├── quality_survey.py            # Khảo sát chất lượng dữ liệu đa ngày
│   │   └── cleaner.py                   # Làm sạch 5 bước -> `data/cleaned/cleaned_day-XX.parquet`
│   ├── features/
│   │   ├── schema.py                    # Đọc và kiểm tra hợp đồng `configs/feature_schema.yaml`
│   │   ├── extractor.py                 # Tổng hợp ma trận Tài khoản × Ngày (Polars)
│   │   ├── history.py                   # Tính các đặc trưng lịch sử cửa sổ trượt 7 ngày (≤ t-1)
│   │   ├── templates.py & template_engine.py  # Định nghĩa và tính các đặc trưng template v4
│   │   └── preprocessor.py              # Chuẩn hoá đặc trưng ra `data/processed/`
│   ├── models/
│   │   ├── base.py & pipeline.py        # Giao diện chuẩn hoá + Imputer/Scaler/Model pipeline
│   │   ├── detectors.py & pyod_detectors.py # Isolation Forest (mặc định), LOF, One-Class SVM
│   │   ├── baselines.py & registry.py   # Factory quản lý danh mục mô hình
│   │   └── benchmark.py                 # Chia train/test theo ngày, huấn luyện và xuất bảng đánh giá
│   ├── baselines/                       # Z-score toàn cục/theo tài khoản, luật ECDF, ngẫu nhiên
│   └── evaluation/
│       ├── split.py                     # Chia tập theo thời gian (`resolve_split_day`, `time_split`)
│       ├── metrics.py & labeled_eval.py # Chỉ số đánh giá label-free và label-aware
│       ├── plots.py                     # Vẽ biểu đồ phân phối điểm và kết quả đánh giá
│       ├── experiment_log.py & manifest.py # Ghi log chạy và run_manifest.json
│
├── scripts/                             # Script hỗ trợ chạy độc lập
│   ├── convert_raw_to_interim.py        # CLI chuyển raw .bz2 -> interim Parquet (day 1..30)
│   ├── validate_interim.py              # CLI kiểm tra toàn vẹn & đối soát interim
│   ├── survey_multi_days_quality.py     # Khảo sát thống kê nhiều ngày
│   ├── normalize_filenames.py & 01_split_events.py # Tiện ích tiền xử lý file
│   ├── diagnostics/                     # Kiểm tra phân chia ngày, phương sai đặc trưng, phân phối điểm
│   ├── evaluation/plot_benchmark_results.py # Vẽ biểu đồ từ kết quả đã lưu
│   └── feature_engineering/             # Kiểm tra phân phối, VIF, ma trận đặc trưng
│
├── docs/
│   ├── project_structure.md             # Tài liệu này
│   ├── data_dictionary.md               # Từ điển 21 cột dữ liệu LANL 4624/4625
│   ├── feature_dictionary.md            # Từ điển 41 đặc trưng cốt lõi (schema v4.1)
│   ├── pipeline_cleaning_and_processing.md # Ghi chép triển khai pipeline làm sạch & xử lý
│   └── feature_engineering/             # Phân tích tương quan đặc trưng + biểu đồ/bảng tham chiếu
│
├── experiments/                         # Đầu ra khi chạy đánh giá (ignore file nặng, giữ .gitkeep)
│   ├── results/
│   ├── models/
│   ├── logs/
│   └── figures/
│
├── notebooks/                           # Notebook khảo sát dữ liệu LANL ban đầu
└── tests/                               # Bộ kiểm thử đơn vị (pytest)
```

## 2. Luồng dữ liệu chính

1. **Thu thập & tách tầng interim (`raw-to-interim`):** `data/raw/wls_day-01..30.bz2` → lọc EventID `4624`/`4625` → `data/interim/event_{4624,4625}/`.
2. **Làm sạch (`clean`):** `src/data/cleaner.py` giữ 11 cột thiết yếu, chuẩn hoá giá trị thiếu, khử trùng lặp → `data/cleaned/cleaned_day-XX.parquet`.
3. **Trích xuất & tiền xử lý (`features`):** `src/features/` tạo ma trận `Tài khoản × Ngày` gồm 41 đặc trưng cốt lõi → `data/processed/feature_matrix_processed.parquet`.
4. **Đánh giá & chạy thử mô hình (`benchmark`):** `src/models/benchmark.py` chia `train`/`test` theo ngày (70%/30% — trên 30 ngày là `train 1–21`, `test 22–30`), fit và chấm điểm mặc định **`isolation_forest`**, xuất kết quả ra `experiments/results/`.
