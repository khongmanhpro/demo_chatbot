import json
import random
import re
from pathlib import Path

import pandas as pd
import typer

app = typer.Typer()


def sanitize_filename(name: str) -> str:
    return re.sub(r'[\\/*?:"<>|]', "_", str(name).strip())


def random_suffix() -> str:
    return f"_{random.randint(10000000, 99999999)}"


def read_table(file_path: Path) -> pd.DataFrame:
    suffix = file_path.suffix.lower()
    if suffix in [".xlsx", ".xls"]:
        return pd.read_excel(file_path)
    elif suffix == ".csv":
        return pd.read_csv(file_path)
    elif suffix == ".json":
        with open(file_path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list) and len(data) > 1 and isinstance(data[0], dict):
            return pd.DataFrame(data)
        else:
            raise ValueError("Định dạng file JSON không đúng yêu cầu: phải là mảng có số phần tử > 1, mỗi phần tử là object.")
    else:
        raise ValueError(f"Định dạng file không được hỗ trợ: {suffix}")


def export_txts(df: pd.DataFrame, output_dir: Path, title_field: str = "Tiêu đề"):
    output_dir.mkdir(parents=True, exist_ok=True)
    df.columns = [c.strip() for c in df.columns]

    if title_field not in df.columns:
        title_field = df.columns[0]  # fallback

    for idx, row in df.iterrows():
        title = str(row.get(title_field, "")).strip()
        if not title:
            title = f"{str(row[df.columns[0]])}{random_suffix()}"
        else:
            title = sanitize_filename(title)

        filename = f"{title}.txt"
        file_path = output_dir / filename

        # Xây dựng nội dung: field: giá trị, mỗi dòng một field
        content = "\n".join(f"{col}: {row[col]}" for col in df.columns)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

    typer.echo(f"✅ Đã export thành công {len(df)} file vào thư mục: {output_dir}")


@app.command()
def convert(
    input_file: Path = typer.Argument(..., help="File input (.xlsx/.xls/.csv/.json)"),
    out_dir: Path = typer.Option("output", help="Thư mục output"),
    title_field: str = typer.Option("Tiêu đề", help="Tên field tiêu đề (dùng cho tên file)"),
):
    """
    Chuyển đổi file dữ liệu có cấu trúc (Excel/CSV/JSON) thành nhiều file .txt.
    """
    try:
        df = read_table(input_file)
        export_txts(df, out_dir, title_field)
    except Exception as e:
        typer.echo(f"❌ Lỗi: {e}", err=True)
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
