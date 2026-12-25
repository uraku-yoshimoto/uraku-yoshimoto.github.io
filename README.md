# 研究者ウェブサイト

ウェブサイト(日英)と CV(PDF、日英)を自動で作り、GitHub Pages で公開するリポジトリです。

業績は次の 3 つを合わせて作ります。

1. **`reports.toml`**: 学会発表や DP の追記。[GPTへの指示.md](GPTへの指示.md) を GPT に渡しておけば、報告するだけで文面ができます。
2. **researchmap の公開ページ**: 毎日 03:00(日本時間)に論文・MISC・発表の新着と修正を読みます。読めない日は前回の内容を使います。
3. **`data/base.json`**: 2026 年 12 月 7 日時点の全データ。経歴・学歴・研究費・担当授業などはここが元です。

同じ業績が researchmap と `reports.toml` の両方にあっても、1 つにまとめて表示します。
経歴など 3 にしかない項目は、researchmap を直しても自動では変わりません。`reports.toml` に足すか、`data/base.json` を直します。

## フォルダ構成

| 場所 | 中身 |
|---|---|
| `config.toml` | サイト設定(researchmap ID、紹介文、外部リンク、メールアドレスなど) |
| `reports.toml` | 学会発表・DP などの追記 |
| `data/base.json` | 業績・経歴の元データ |
| `images/` | 論文ごとの画像(絵画・グラフなど、何枚でも)。`images/<researchmap ID>/` に置く。詳しくは [images/README.md](images/README.md) |
| `images.toml` | 画像のキャプション(任意) |
| `assets/` | 見た目(CSS)、スクリプト、アイコン、顔写真 |
| `scripts/` | サイトと CV を作るプログラム(Python 標準ライブラリ + Pillow) |
| `.github/workflows/deploy.yml` | 毎日の自動更新と公開の設定 |

## 普段の使い方

- **学会・DP を追加する** → GPT に報告し、返ってきた文面を `reports.toml` の末尾に貼って commit。数分で反映されます。
- **researchmap を更新した** → 翌朝に反映されます(論文・MISC・発表)。
  すぐに反映したいときは GitHub のリポジトリ画面 → **Actions** → **Build and deploy** → **Run workflow**。
- **画像を追加する** → `images/<ID>/` に PNG などを置いて commit & push。数分で反映されます。
- **紹介文やリンクを変える** → `config.toml` を編集して commit & push。

開かなくなったリンク(404 やサーバー停止)は、ビルドのたびに調べてボタンを隠します。直れば次の更新で自動的に戻ります。
PDF に直接リンクするのは PRI Discussion Paper だけです。

researchmap で「非公開」にした業績はサイトにも CV にも出ません。

### CV の「最終更新」日付

CV の内容が前回の公開から変わった日に、その日の日付に更新されます。
変化がない日は日付は変わりません。公開前は、ビルドした日の日付になります。

## 手元で確認する

```powershell
python scripts/build.py
```

```powershell
python -m http.server 8000 -d _site
```

ブラウザで http://localhost:8000 を開きます。`--offline` を付けると researchmap を読まずに作ります。
CV の PDF 作成には Chrome か Edge を使います(インストール済みなら自動で見つけます)。

## 初回の公開手順(GitHub Pages)

1. **メールアドレスを隠す設定**(GitHub の Settings → Emails)
   - 「Keep my email addresses private」をオン
   - 「Block command line pushes that expose my email」をオン
   - 表示される `数字+ユーザー名@users.noreply.github.com` をコミット用アドレスとして使います。
2. **リポジトリを作る**: 名前を `ユーザー名.github.io` にすると、サイトの URL が `https://ユーザー名.github.io/` になります。Public で作成します(無料プランの Pages は Public が必要)。
3. **Pages の設定**: リポジトリの Settings → Pages → Build and deployment の Source を **GitHub Actions** にします。
4. このフォルダを push します。
5. 公開されたら `config.toml` の `url` に公開 URL を書いて push します(CV に URL が載り、更新日の判定が正確になります)。

### メールアドレスについて

- コミットには GitHub の noreply アドレスだけを使うので、個人・Workspace のアドレスは公開されません。
- サイトと CV にメールを載せたいときだけ、`config.toml` の `email` に書きます。
