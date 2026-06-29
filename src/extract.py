import pandas as pd

RAW_PATH = "data/raw/train.csv"

def extract():
    print("Extracting data from CSV...")
    df = pd.read_csv(RAW_PATH)
    df['date'] = pd.to_datetime(df['date'])
    
    print(f"  Rows loaded : {len(df):,}")
    print(f"  Columns     : {list(df.columns)}")
    print(f"  Nulls       : {df.isnull().sum().sum()}")
    print(f"  Date range  : {df['date'].min().date()} → {df['date'].max().date()}")
    
    return df

if __name__ == "__main__":
    df = extract()
    print(df.head())