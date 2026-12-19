#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
maanim 変換ツール GUI版 (新形式 → 旧形式 専用)
- フォルダツリー構造を維持して一括変換
- 出力先: 入力フォルダと同階層に {フォルダ名}_old を作成
- 変換方向固定: 新形式(フォーク) → 旧形式(本家BCU)
"""

import sys
import threading
from pathlib import Path
from tkinter import (
    Tk, Frame, Label, Button, Entry, StringVar, IntVar,
    Checkbutton, Listbox, Scrollbar, filedialog,
    messagebox, Text, END, DISABLED, NORMAL
)
import tkinter.ttk as ttk

# 既存の変換ロジックをインポート
sys.path.insert(0, str(Path(__file__).parent))
from maanim_converter import (
    Format, convert_file
)


class MaanimConverterGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("maanim 変換ツール (新形式 → 旧形式)")
        self.root.geometry("700x550")
        self.root.minsize(600, 450)

        # 状態変数
        self.input_files = []  # List[Path] - ファイル指定モード用
        self.input_dir = StringVar()  # フォルダ一括モード用
        self.recursive = IntVar(value=1)  # デフォルトON: サブフォルダも含める
        self.pattern = StringVar(value="*.txt")

        self._build_ui()

    def _build_ui(self):
        # メインフレーム
        main = Frame(self.root, padx=10, pady=10)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(2, weight=1)  # 設定エリアを伸縮
        main.rowconfigure(4, weight=1)  # ログエリアを伸縮

        # --- タイトル/説明 ---
        title_frame = Frame(main)
        title_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        Label(title_frame, text="🔄 maanim 変換ツール", font=("", 14, "bold")).pack(anchor="w")
        Label(title_frame, text="新形式(フォーク) → 旧形式(本家BCU) へ変換します",
              fg="gray").pack(anchor="w")

        # --- 入力モード選択 ---
        mode_frame = ttk.LabelFrame(main, text="入力方法", padding=10)
        mode_frame.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        mode_frame.columnconfigure(0, weight=1)

        self.mode_var = StringVar(value="folder")  # デフォルト: フォルダ一括
        Radiobutton(mode_frame, text="ファイル指定（複数選択可）", variable=self.mode_var,
                    value="files", command=self._on_mode_change).grid(row=0, column=0, sticky="w")
        Radiobutton(mode_frame, text="フォルダ一括変換（サブフォルダ含む・構造維持）", variable=self.mode_var,
                    value="folder", command=self._on_mode_change).grid(row=0, column=1, sticky="w", padx=20)

        # --- モード切替コンテナ ---
        self.mode_container = Frame(main)
        self.mode_container.grid(row=2, column=0, sticky="nsew", pady=(0, 10))
        self.mode_container.columnconfigure(0, weight=1)
        self.mode_container.rowconfigure(0, weight=1)

        # ファイル指定モード用フレーム
        self.files_frame = Frame(self.mode_container)
        self.files_frame.grid(row=0, column=0, sticky="nsew")
        self.files_frame.columnconfigure(0, weight=1)
        self.files_frame.rowconfigure(0, weight=1)
        self._build_files_frame()

        # フォルダ一括モード用フレーム
        self.folder_frame = Frame(self.mode_container)
        self.folder_frame.grid(row=0, column=0, sticky="nsew")
        self.folder_frame.columnconfigure(1, weight=1)
        self._build_folder_frame()

        # 初期表示: フォルダモード
        self._on_mode_change()

        # --- オプション設定 ---
        opt_frame = ttk.LabelFrame(main, text="オプション", padding=10)
        opt_frame.grid(row=3, column=0, sticky="ew", pady=(0, 10))

        Label(opt_frame, text="ファイルパターン:").grid(row=0, column=0, sticky="w", padx=5)
        Entry(opt_frame, textvariable=self.pattern, width=20).grid(row=0, column=1, sticky="w", padx=5)

        Checkbutton(opt_frame, text="サブフォルダも再帰的に処理する",
                    variable=self.recursive).grid(row=0, column=2, sticky="w", padx=20)

        Label(opt_frame, text="※ 変換方向は固定: 新形式(フォーク) → 旧形式(本家BCU)",
              fg="gray").grid(row=1, column=0, columnspan=3, sticky="w", pady=(5, 0))

        # --- 実行ボタン ---
        exec_frame = Frame(main)
        exec_frame.grid(row=4, column=0, sticky="ew", pady=10)

        self.convert_btn = Button(exec_frame, text="🔄 変換実行 (新→旧)", command=self._start_conversion,
                                  bg="#4CAF50", fg="white", font=("", 11, "bold"), height=2)
        self.convert_btn.pack(fill="x")

        # --- ログ出力 ---
        log_frame = ttk.LabelFrame(main, text="ログ", padding=5)
        log_frame.grid(row=5, column=0, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)

        self.log_text = Text(log_frame, height=10, state=DISABLED, wrap="word")
        self.log_text.grid(row=0, column=0, sticky="nsew")

        log_scroll = Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        log_scroll.grid(row=0, column=1, sticky="ns")
        self.log_text.config(yscrollcommand=log_scroll.set)

        # 進捗バー
        self.progress = ttk.Progressbar(main, mode="determinate")
        self.progress.grid(row=6, column=0, sticky="ew", pady=(5, 0))

    def _build_files_frame(self):
        """ファイル指定モードのUI構築"""
        list_frame = Frame(self.files_frame)
        list_frame.grid(row=0, column=0, sticky="nsew")
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)

        self.file_listbox = Listbox(list_frame, height=8, selectmode="extended")
        self.file_listbox.grid(row=0, column=0, sticky="nsew")

        scrollbar = Scrollbar(list_frame, orient="vertical", command=self.file_listbox.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.file_listbox.config(yscrollcommand=scrollbar.set)

        btn_frame = Frame(self.files_frame)
        btn_frame.grid(row=1, column=0, sticky="ew", pady=5)

        Button(btn_frame, text="ファイル追加", command=self._add_files).pack(side="left", padx=2)
        Button(btn_frame, text="選択削除", command=self._remove_selected).pack(side="left", padx=2)
        Button(btn_frame, text="全クリア", command=self._clear_files).pack(side="left", padx=2)

        Label(self.files_frame, text="💡 ファイルをリストにドラッグ&ドロップも可能",
              fg="gray").grid(row=2, column=0, sticky="w", pady=(5, 0))

        try:
            from tkinterdnd2 import DND_FILES, TkinterDnD
            if isinstance(self.root, TkinterDnD.Tk):
                self.file_listbox.drop_target_register(DND_FILES)
                self.file_listbox.dnd_bind('<<Drop>>', self._on_drop)
        except ImportError:
            pass

    def _build_folder_frame(self):
        """フォルダ一括モードのUI構築"""
        Label(self.folder_frame, text="入力フォルダ:").grid(row=0, column=0, sticky="w", pady=2)
        Entry(self.folder_frame, textvariable=self.input_dir).grid(row=0, column=1, sticky="ew", padx=5)
        Button(self.folder_frame, text="選択", command=self._choose_input_dir).grid(row=0, column=2)

        # 説明ラベル
        Label(self.folder_frame, text="→ 入力フォルダと同階層に {フォルダ名}_old を作成して出力",
              fg="blue").grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 5))

        Label(self.folder_frame, text="例: D:/data/animations/attack/\n    → D:/data/animations/attack_old/ に同構造で出力",
              fg="gray", justify="left").grid(row=2, column=0, columnspan=3, sticky="w")

    def _on_mode_change(self):
        """モード切替"""
        if self.mode_var.get() == "files":
            self.folder_frame.grid_remove()
            self.files_frame.grid()
        else:
            self.files_frame.grid_remove()
            self.folder_frame.grid()
        self.mode_container.update_idletasks()

    def _add_files(self):
        files = filedialog.askopenfilenames(
            title="maanim ファイルを選択",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        for f in files:
            p = Path(f)
            if p not in self.input_files:
                self.input_files.append(p)
                self.file_listbox.insert(END, str(p))

    def _remove_selected(self):
        for idx in reversed(self.file_listbox.curselection()):
            self.file_listbox.delete(idx)
            del self.input_files[idx]

    def _clear_files(self):
        self.file_listbox.delete(0, END)
        self.input_files.clear()

    def _on_drop(self, event):
        """ドラッグ&ドロップでファイル追加"""
        files = self.root.tk.splitlist(event.data)
        for f in files:
            p = Path(f)
            if p.suffix.lower() == ".txt" and p not in self.input_files:
                self.input_files.append(p)
                self.file_listbox.insert(END, str(p))

    def _choose_input_dir(self):
        d = filedialog.askdirectory(title="変換したいファイルを含むフォルダを選択")
        if d:
            self.input_dir.set(d)

    def _log(self, msg):
        self.log_text.config(state=NORMAL)
        self.log_text.insert(END, msg + "\n")
        self.log_text.see(END)
        self.log_text.config(state=DISABLED)

    def _start_conversion(self):
        # バリデーション
        if self.mode_var.get() == "files":
            if not self.input_files:
                messagebox.showwarning("エラー", "変換するファイルを追加してください")
                return
        else:
            if not self.input_dir.get():
                messagebox.showwarning("エラー", "入力フォルダを指定してください")
                return
            in_path = Path(self.input_dir.get())
            if not in_path.exists():
                messagebox.showwarning("エラー", "指定されたフォルダが存在しません")
                return

        # UI 無効化
        self.convert_btn.config(state=DISABLED, text="変換中...")
        self.progress["value"] = 0
        self.log_text.config(state=NORMAL)
        self.log_text.delete(1.0, END)
        self.log_text.config(state=DISABLED)

        # バックグラウンド実行
        threading.Thread(target=self._run_conversion, daemon=True).start()

    def _run_conversion(self):
        try:
            if self.mode_var.get() == "files":
                self._convert_files()
            else:
                self._convert_folder_tree()
        except Exception as e:
            self._log(f"❌ エラー: {e}")
            messagebox.showerror("変換エラー", str(e))
        finally:
            self.root.after(0, lambda: self.convert_btn.config(state=NORMAL, text="🔄 変換実行 (新→旧)"))

    def _convert_files(self):
        """ファイル指定モード: 各ファイルを同フォルダに _old 付きで出力"""
        total = len(self.input_files)
        success = 0

        for i, inp in enumerate(self.input_files):
            inp_path = Path(inp)
            out_path = inp_path.with_stem(inp_path.stem + "_old")

            self.root.after(0, lambda m=f"[{i+1}/{total}] {inp_path.name} → {out_path.name}": self._log(m))

            try:
                convert_file(inp_path, out_path, Format.OLD, Format.AUTO)
                self.root.after(0, lambda: self._log(f"  ✅ 成功"))
                success += 1
            except Exception as e:
                self.root.after(0, lambda e=e: self._log(f"  ❌ 失敗: {e}"))

            self.root.after(0, lambda v=(i+1)/total*100: setattr(self.progress, "value", v))

        self.root.after(0, lambda: self._log(f"\n🎉 完了: {success}/{total} 件成功"))

    def _convert_folder_tree(self):
        """フォルダ一括モード: ツリー構造維持して {フォルダ名}_old に出力"""
        in_root = Path(self.input_dir.get())
        pattern = self.pattern.get()
        recursive = bool(self.recursive.get())

        # 出力ルート: 入力フォルダの親 / {入力フォルダ名}_old
        out_root = in_root.parent / (in_root.name + "_old")

        self.root.after(0, lambda: self._log(f"📁 入力: {in_root}"))
        self.root.after(0, lambda: self._log(f"📁 出力: {out_root}"))
        self.root.after(0, lambda: self._log(f"🔍 パターン: {pattern} {'(再帰)' if recursive else '(非再帰)'}"))

        # ファイル収集
        if recursive:
            files = list(in_root.rglob(pattern))
        else:
            files = list(in_root.glob(pattern))

        # .txt ファイルのみフィルタ
        files = [f for f in files if f.is_file() and f.suffix.lower() == ".txt"]

        if not files:
            self.root.after(0, lambda: self._log("⚠️ 対象ファイルが見つかりませんでした"))
            return

        self.root.after(0, lambda: self._log(f"📄 対象ファイル: {len(files)} 件"))

        # 出力ディレクトリ作成
        out_root.mkdir(parents=True, exist_ok=True)

        success = 0
        for i, inp_path in enumerate(files):
            # 相対パスを保持して出力先決定
            rel_path = inp_path.relative_to(in_root)
            out_path = out_root / rel_path

            # 出力ディレクトリ作成
            out_path.parent.mkdir(parents=True, exist_ok=True)

            # ファイル名に _old 付与
            out_path = out_path.with_stem(out_path.stem + "_old")

            self.root.after(0, lambda m=f"[{i+1}/{len(files)}] {rel_path} → {out_path.relative_to(out_root)}": self._log(m))

            try:
                convert_file(inp_path, out_path, Format.OLD, Format.AUTO)
                self.root.after(0, lambda: self._log(f"  ✅ 成功"))
                success += 1
            except Exception as e:
                self.root.after(0, lambda e=e: self._log(f"  ❌ 失敗: {e}"))

            self.root.after(0, lambda v=(i+1)/len(files)*100: setattr(self.progress, "value", v))

        self.root.after(0, lambda: self._log(f"\n🎉 完了: {success}/{len(files)} 件成功"))
        self.root.after(0, lambda: self._log(f"📂 出力フォルダ: {out_root}"))


def main():
    # tkinterdnd2 対応（D&D有効化）
    try:
        from tkinterdnd2 import TkinterDnD
        root = TkinterDnD.Tk()
    except ImportError:
        root = Tk()

    app = MaanimConverterGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()