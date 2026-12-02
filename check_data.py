
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "real_df_final(kdi+800+add).csv"

# CSV 불러오기
df = pd.read_csv(DATA_PATH)

# 불필요한 인덱스 컬럼 제거
df = df.drop(columns=["Unnamed: 0"], errors="ignore")

# 데이터 확인
print("데이터 크기:", df.shape)
print("\n컬럼 목록:")
print(df.columns.tolist())

print("\n중복 doc_id:", df["doc_id"].duplicated().sum())
print("term 결측치:", df["term"].isna().sum())
print("definition 결측치:", df["definition"].isna().sum())
