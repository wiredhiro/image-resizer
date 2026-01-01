"""
GCP Cloud Functions - 画像リサイズサービス
Cloud Storageへのアップロードをトリガーに、複数サイズの画像を生成
"""

import os
from io import BytesIO
from google.cloud import storage
from PIL import Image
import functions_framework

# リサイズ設定
RESIZE_CONFIGS = {
    "thumbnail": (150, 150),
    "medium": (500, 500),
    "large": (1200, 1200),
}

# 対応する画像形式
SUPPORTED_FORMATS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}

# 出力バケット名（環境変数から取得、デフォルトは入力と同じバケット）
OUTPUT_BUCKET = os.environ.get("OUTPUT_BUCKET", None)


@functions_framework.cloud_event
def resize_image(cloud_event):
    """
    Cloud Storageトリガー: 画像がアップロードされたらリサイズ処理を実行
    """
    data = cloud_event.data
    bucket_name = data["bucket"]
    file_name = data["name"]

    # uploads/ フォルダ以外は無視
    if not file_name.startswith("uploads/"):
        print(f"Skipping: {file_name} (not in uploads/ folder)")
        return

    # リサイズ済み画像は無視（無限ループ防止）
    if "/resized/" in file_name:
        print(f"Skipping: {file_name} (already resized)")
        return

    # ファイル拡張子チェック
    _, ext = os.path.splitext(file_name.lower())
    if ext not in SUPPORTED_FORMATS:
        print(f"Skipping: {file_name} (unsupported format: {ext})")
        return

    print(f"Processing: {file_name}")

    # Cloud Storageクライアント初期化
    storage_client = storage.Client()
    source_bucket = storage_client.bucket(bucket_name)
    source_blob = source_bucket.blob(file_name)

    # 出力先バケット
    output_bucket_name = OUTPUT_BUCKET or bucket_name
    output_bucket = storage_client.bucket(output_bucket_name)

    # 画像をダウンロード
    image_data = source_blob.download_as_bytes()
    original_image = Image.open(BytesIO(image_data))

    # RGBA対応（PNG透過など）
    if original_image.mode in ("RGBA", "LA", "P"):
        # 透過がある場合は白背景に合成
        background = Image.new("RGB", original_image.size, (255, 255, 255))
        if original_image.mode == "P":
            original_image = original_image.convert("RGBA")
        background.paste(original_image, mask=original_image.split()[-1])
        original_image = background
    elif original_image.mode != "RGB":
        original_image = original_image.convert("RGB")

    # 元のファイル名（パスなし）
    base_name = os.path.basename(file_name)
    name_without_ext = os.path.splitext(base_name)[0]

    # 各サイズにリサイズして保存
    for size_name, dimensions in RESIZE_CONFIGS.items():
        resized_image = resize_with_aspect_ratio(original_image, dimensions)

        # WebP形式で保存
        output_buffer = BytesIO()
        resized_image.save(output_buffer, format="WEBP", quality=85)
        output_buffer.seek(0)

        # 出力パス: resized/{size_name}/{original_name}.webp
        output_path = f"resized/{size_name}/{name_without_ext}.webp"
        output_blob = output_bucket.blob(output_path)
        output_blob.upload_from_file(output_buffer, content_type="image/webp")

        print(f"Created: {output_path} ({dimensions[0]}x{dimensions[1]})")

    print(f"Completed: {file_name}")


def resize_with_aspect_ratio(image: Image.Image, max_size: tuple) -> Image.Image:
    """
    アスペクト比を維持してリサイズ
    max_size: (width, height) の最大サイズ
    """
    original_width, original_height = image.size
    max_width, max_height = max_size

    # アスペクト比を計算
    ratio = min(max_width / original_width, max_height / original_height)

    # 元画像より大きくならないようにする
    if ratio >= 1:
        return image.copy()

    new_width = int(original_width * ratio)
    new_height = int(original_height * ratio)

    # 高品質リサイズ
    return image.resize((new_width, new_height), Image.LANCZOS)
