# バトオペ2 カスタムパーツ最適化システム

## 起動方法（PowerShell）

### 1. バックエンド（FastAPI）
```powershell
$env:PYTHONPATH = "backend"
uvicorn app.api.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. フロントエンド（Vite + React）
別ターミナルで実行:
```powershell
Set-Location frontend
npm run dev
```

ブラウザで `http://localhost:5173` を開きます。

## データ更新（CLI）
```powershell
$env:PYTHONPATH = "backend"
# 参照データ（カスタムパーツ・拡張スキル・強化詳細）
python -m app.crawler.cli refs --refresh
# 全MS（キャッシュ済みはスキップ、未取得のみ取得）
python -m app.crawler.cli ms
```

## テスト実行
```powershell
pytest -v
```
