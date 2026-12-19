#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
maanim 変換ツール - Streamlit Web版
新形式(フォーク) → 旧形式(本家BCU) 変換
ローカル実行: streamlit run streamlit_app.py
"""

import sys
import zipfile
import io
from pathlib import Path
import streamlit as st

# 既存の変換ロジックをインポート
sys.path.insert(0, str(Path(__file__).parent))
from maanim_converter import Format, convert_file, detect_format


# ページ設定
st.set_page_config(
    page_title="maanim 変換ツール (新→旧)",
    page_icon="🔄",
    layout="wide",
    initial_sidebar_state="expanded"
)

# カスタムCSS
st.markdown("""
<style>
    .main > div { padding-top: 2rem; }
    .stButton > button { width: 100%; height: 3rem; font-size: 1.1rem; }
    .success-box { padding: 1rem; border-radius: 0.5rem; background-color: #d4edda; border: 1px solid #c3e6cb; }
    .info-box { padding: 1rem; border-radius: 0.5rem; background-color: #d1ecf1; border: 1px solid #bee5eb; }
</style>
""", unsafe_allow_html=True)


def convert_single_file(uploaded_file, src_format):
    """単一ファイル変換"""
    try:
        content = uploaded_file.read()
        # 一時ファイルとして保存して変換
        import tempfile
        with tempfile.NamedTemporaryFile(mode='wb', suffix='.txt', delete=False) as tmp_in:
            tmp_in.write(content)
            tmp_in_path = Path(tmp_in.name)

        tmp_out_path = tmp_in_path.with_stem(tmp_in_path.stem + "_old")

        convert_file(tmp_in_path, tmp_out_path, Format.OLD, src_format)

        # 結果読み込み
        with open(tmp_out_path, 'rb') as f:
            result_content = f.read()

        # クリーンアップ
        tmp_in_path.unlink(missing_ok=True)
        tmp_out_path.unlink(missing_ok=True)

        return result_content, None
    except Exception as e:
        return None, str(e)


def convert_folder_tree(files_dict, src_format):
    """フォルダツリー変換: files_dict = {relative_path: content_bytes}"""
    results = {}
    errors = {}

    for rel_path, content in files_dict.items():
        try:
            import tempfile
            with tempfile.NamedTemporaryFile(mode='wb', suffix='.txt', delete=False) as tmp_in:
                tmp_in.write(content)
                tmp_in_path = Path(tmp_in.name)

            tmp_out_path = tmp_in_path.with_stem(tmp_in_path.stem + "_old")

            convert_file(tmp_in_path, tmp_out_path, Format.OLD, src_format)

            with open(tmp_out_path, 'rb') as f:
                results[rel_path] = f.read()

            tmp_in_path.unlink(missing_ok=True)
            tmp_out_path.unlink(missing_ok=True)
        except Exception as e:
            errors[rel_path] = str(e)

    return results, errors


def create_zip(results_dict):
    """結果をZIPにまとめる"""
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        for rel_path, content in results_dict.items():
            # ファイル名に _old 付与
            p = Path(rel_path)
            out_name = p.with_stem(p.stem + "_old").name
            # ディレクトリ構造維持
            zip_path = str(p.parent / out_name) if p.parent != Path('.') else out_name
            zf.writestr(zip_path, content)
    zip_buffer.seek(0)
    return zip_buffer


# --- サイドバー ---
with st.sidebar:
    st.header("🔄 maanim 変換ツール")
    st.markdown("**新形式(フォーク) → 旧形式(本家BCU)**")
    st.divider()

    st.markdown("### 使い方")
    st.markdown("""
    1. **モード選択**: 単一ファイル / 複数ファイル / ZIPフォルダ
    2. **ファイル選択**: `.txt` ファイルをアップロード
    3. **変換実行**: ボタンを押す
    4. **ダウンロード**: 結果を個別/ZIPで取得
    """)
    st.divider()
    st.caption("※ 変換方向は固定: 新→旧のみ")
    st.caption("※ フォルダ構造は維持されます")


# --- メイン ---
st.title("🔄 maanim 形式変換ツール")
st.markdown("**新形式(BCUフォーク) → 旧形式(本家BCU)** へ変換します")

# モード選択
mode = st.radio(
    "入力モード",
    ["📄 単一ファイル", "📁 複数ファイル", "📦 ZIPフォルダ(構造維持)"],
    horizontal=True
)

src_format = Format.AUTO  # 自動判定固定

# セッションステート初期化
if 'results' not in st.session_state:
    st.session_state.results = {}
if 'errors' not in st.session_state:
    st.session_state.errors = {}

# --- 単一ファイル ---
if mode == "📄 単一ファイル":
    uploaded = st.file_uploader(
        "maanim ファイル (.txt) を選択",
        type=['txt'],
        accept_multiple_files=False
    )

    if uploaded:
        st.info(f"📄 {uploaded.name} ({uploaded.size:,} bytes)")

        # 形式判定表示
        content_preview = uploaded.read(500)
        uploaded.seek(0)
        fmt = detect_format(Path(uploaded.name))  # 簡易判定
        st.caption(f"検出形式: **{fmt.value}**")

        if st.button("🔄 変換実行", type="primary"):
            with st.spinner("変換中..."):
                result, error = convert_single_file(uploaded, src_format)

            if error:
                st.error(f"❌ 変換失敗: {error}")
            else:
                st.success("✅ 変換成功!")
                st.session_state.results = {uploaded.name: result}
                st.session_state.errors = {}

# --- 複数ファイル ---
elif mode == "📁 複数ファイル":
    uploaded_files = st.file_uploader(
        "maanim ファイル (.txt) を複数選択",
        type=['txt'],
        accept_multiple_files=True
    )

    if uploaded_files:
        st.info(f"📁 {len(uploaded_files)} ファイル選択済み")
        for f in uploaded_files:
            st.caption(f"  • {f.name} ({f.size:,} bytes)")

        if st.button("🔄 一括変換実行", type="primary"):
            results = {}
            errors = {}

            progress = st.progress(0)
            status = st.empty()

            for i, f in enumerate(uploaded_files):
                status.text(f"処理中: {f.name} ({i+1}/{len(uploaded_files)})")
                result, error = convert_single_file(f, src_format)

                if error:
                    errors[f.name] = error
                else:
                    results[f.name] = result

                progress.progress((i + 1) / len(uploaded_files))

            status.empty()
            progress.empty()

            st.session_state.results = results
            st.session_state.errors = errors

            if results:
                st.success(f"✅ 完了: {len(results)} 成功 / {len(errors)} 失敗")
            else:
                st.error("❌ すべて失敗しました")

# --- ZIPフォルダ ---
elif mode == "📦 ZIPフォルダ(構造維持)":
    uploaded_zip = st.file_uploader(
        "フォルダ構造ごとZIPでアップロード (.zip)",
        type=['zip'],
        accept_multiple_files=False
    )

    if uploaded_zip:
        st.info(f"📦 {uploaded_zip.name} ({uploaded_zip.size:,} bytes)")

        # ZIP内部構造表示
        with zipfile.ZipFile(uploaded_zip, 'r') as zf:
            txt_files = [n for n in zf.namelist() if n.lower().endswith('.txt') and not n.endswith('/')]

        st.caption(f"対象 .txt ファイル: {len(txt_files)} 件")
        with st.expander("ファイル一覧"):
            for n in txt_files:
                st.caption(f"  • {n}")

        if st.button("🔄 構造維持で変換", type="primary"):
            # ZIP読み込み
            files_dict = {}
            with zipfile.ZipFile(uploaded_zip, 'r') as zf:
                for name in txt_files:
                    files_dict[name] = zf.read(name)

            with st.spinner("変換中..."):
                results, errors = convert_folder_tree(files_dict, src_format)

            st.session_state.results = results
            st.session_state.errors = errors

            if results:
                st.success(f"✅ 完了: {len(results)} 成功 / {len(errors)} 失敗")
            else:
                st.error("❌ すべて失敗しました")

# --- 結果表示・ダウンロード ---
if st.session_state.results:
    st.divider()
    st.subheader("📥 変換結果")

    # エラー表示
    if st.session_state.errors:
        with st.expander(f"⚠️ 失敗したファイル ({len(st.session_state.errors)} 件)"):
            for name, err in st.session_state.errors.items():
                st.error(f"{name}: {err}")

    # ダウンロードボタン
    col1, col2 = st.columns(2)

    with col1:
        # 個別ダウンロード
        for name, content in st.session_state.results.items():
            p = Path(name)
            out_name = p.with_stem(p.stem + "_old").name
            st.download_button(
                f"⬇️ {out_name}",
                data=content,
                file_name=out_name,
                mime="text/plain",
                use_container_width=True
            )

    with col2:
        # ZIP一括ダウンロード
        if len(st.session_state.results) > 1:
            zip_data = create_zip(st.session_state.results)
            st.download_button(
                "📦 全部まとめてZIPダウンロード",
                data=zip_data,
                file_name="maanim_converted_old.zip",
                mime="application/zip",
                type="primary",
                use_container_width=True
            )
        else:
            # 単一ファイルでもZIP提供
            zip_data = create_zip(st.session_state.results)
            st.download_button(
                "📦 ZIPでダウンロード",
                data=zip_data,
                file_name="maanim_converted_old.zip",
                mime="application/zip",
                use_container_width=True
            )

# フッター
st.divider()
st.caption("""
**仕様**: 入力ファイルはUTF-8エンコーディング前提 / 変換: 新形式(フォーク)→旧形式(本家) /
出力: ファイル名に `_old` サフィックス付与 / フォルダ構造維持(ZIPモード)
""")

# 開発者向け情報
with st.expander("🔧 開発者情報"):
    st.code("""
# ローカル実行
pip install streamlit
streamlit run streamlit_app.py

# 公開デプロイ (無料)
# 1. GitHubにpush
# 2. https://share.streamlit.io でリポジトリ連携
# 3. 自動で公開URL発行
    """, language="bash")