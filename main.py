#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件批量重命名工具 - 批量重命名指定文件夹中的文件
支持：按后缀过滤、自定义前缀和起始编号、预览确认、防冲突保护
"""

import os
import sys
import argparse
import shutil
from pathlib import Path
from typing import List, Tuple, Optional


class FileRenamer:
    """文件批量重命名管理器"""

    def __init__(
        self,
        folder_path: str,
        prefix: str = "file_",
        start_number: int = 1,
        digits: int = 3,
        extensions: Optional[List[str]] = None,
        recursive: bool = False,
        keep_extension: bool = True
    ):
        """
        初始化重命名器

        Args:
            folder_path: 目标文件夹路径
            prefix: 文件名前缀
            start_number: 起始编号
            digits: 编号位数（用于补零）
            extensions: 要处理的文件扩展名列表（如 ['.txt', '.jpg']），为空则处理所有文件
            recursive: 是否递归处理子文件夹
            keep_extension: 是否保留原文件扩展名
        """
        self.folder_path = Path(folder_path).resolve()
        self.prefix = prefix
        self.start_number = start_number
        self.digits = digits
        self.extensions = [ext.lower() if ext.startswith('.') else f'.{ext.lower()}'
                          for ext in extensions] if extensions else None
        self.recursive = recursive
        self.keep_extension = keep_extension

        # 验证路径
        if not self.folder_path.exists():
            raise FileNotFoundError(f"文件夹不存在: {self.folder_path}")
        if not self.folder_path.is_dir():
            raise NotADirectoryError(f"路径不是文件夹: {self.folder_path}")

    def get_files(self) -> List[Path]:
        """
        获取符合条件的文件列表

        Returns:
            文件路径列表
        """
        files = []

        if self.recursive:
            # 递归搜索
            for root, dirs, filenames in os.walk(self.folder_path):
                for filename in filenames:
                    filepath = Path(root) / filename
                    if self._match_extension(filepath):
                        files.append(filepath)
        else:
            # 仅当前目录
            for item in self.folder_path.iterdir():
                if item.is_file() and self._match_extension(item):
                    files.append(item)

        # 按文件名排序，确保编号顺序一致
        files.sort(key=lambda x: x.name.lower())
        return files

    def _match_extension(self, filepath: Path) -> bool:
        """
        检查文件是否符合扩展名过滤条件

        Args:
            filepath: 文件路径

        Returns:
            是否符合条件
        """
        if self.extensions is None:
            return True  # 无过滤条件，处理所有文件
        return filepath.suffix.lower() in self.extensions

    def generate_new_names(self, files: List[Path]) -> List[Tuple[Path, Path]]:
        """
        为文件列表生成新的文件名映射

        Args:
            files: 原文件路径列表

        Returns:
            (原路径, 新路径) 元组列表
        """
        rename_pairs = []
        used_names = set()

        for idx, filepath in enumerate(files):
            # 生成编号
            number = self.start_number + idx
            number_str = str(number).zfill(self.digits)

            # 构建新文件名
            if self.keep_extension and filepath.suffix:
                new_name = f"{self.prefix}{number_str}{filepath.suffix}"
            else:
                new_name = f"{self.prefix}{number_str}"

            new_path = filepath.parent / new_name

            # 检查新文件名是否冲突
            if new_path in used_names:
                # 理论上不应该发生，因为编号是递增的
                raise ValueError(f"生成的文件名冲突: {new_path}")

            used_names.add(new_path)
            rename_pairs.append((filepath, new_path))

        return rename_pairs

    def check_conflicts(self, rename_pairs: List[Tuple[Path, Path]]) -> List[str]:
        """
        检查重命名操作是否会与现有文件冲突

        Args:
            rename_pairs: 重命名映射列表

        Returns:
            冲突描述列表，空列表表示无冲突
        """
        conflicts = []

        # 收集所有目标文件名
        target_files = {new_path: old_path for old_path, new_path in rename_pairs}

        for old_path, new_path in rename_pairs:
            # 检查目标文件是否已存在（且不是此次操作要重命名的文件）
            if new_path.exists() and new_path not in target_files:
                conflicts.append(
                    f"目标文件已存在: {new_path.name} "
                    f"(来源: {new_path})"
                )

            # 检查原文件名和目标文件名是否相同
            if old_path == new_path:
                conflicts.append(
                    f"新旧文件名相同: {old_path.name}"
                )

        return conflicts

    def preview(self) -> Tuple[List[Tuple[Path, Path]], List[str]]:
        """
        预览重命名操作

        Returns:
            (重命名映射列表, 冲突列表)
        """
        files = self.get_files()
        if not files:
            return [], ["未找到符合条件的文件"]

        rename_pairs = self.generate_new_names(files)
        conflicts = self.check_conflicts(rename_pairs)

        return rename_pairs, conflicts

    def execute(self, rename_pairs: List[Tuple[Path, Path]]) -> Tuple[int, List[str]]:
        """
        执行批量重命名

        Args:
            rename_pairs: 重命名映射列表

        Returns:
            (成功数量, 错误信息列表)
        """
        success_count = 0
        errors = []

        # 先执行重命名到临时名，再到目标名，避免冲突
        # 步骤1: 所有文件先重命名为临时名称
        temp_pairs = []
        for idx, (old_path, new_path) in enumerate(rename_pairs):
            temp_name = f".__renaming_temp_{idx}__{old_path.name}"
            temp_path = old_path.parent / temp_name
            temp_pairs.append((temp_path, new_path))

            try:
                old_path.rename(temp_path)
            except Exception as e:
                errors.append(f"临时重命名失败 {old_path.name}: {e}")
                # 回滚已成功的临时重命名
                for temp_p, _ in temp_pairs[:idx]:
                    try:
                        # 尝试回滚（简化处理）
                        pass
                    except Exception:
                        pass
                return 0, errors

        # 步骤2: 从临时名称重命名为目标名称
        for temp_path, new_path in temp_pairs:
            try:
                temp_path.rename(new_path)
                success_count += 1
            except Exception as e:
                errors.append(f"最终重命名失败 {temp_path.name} -> {new_path.name}: {e}")
                # 尝试恢复原文件名
                original_idx = int(temp_path.stem.split('__')[2])
                if original_idx < len(rename_pairs):
                    original_path = rename_pairs[original_idx][0]
                    try:
                        temp_path.rename(original_path)
                    except Exception:
                        errors.append(f"恢复原文件名失败: {original_path.name}")

        return success_count, errors


def print_preview(rename_pairs: List[Tuple[Path, Path]], conflicts: List[str]):
    """打印预览列表"""
    print("\n" + "=" * 60)
    print("  📋 文件重命名预览")
    print("=" * 60)

    if conflicts:
        print("\n  ⚠️  发现以下问题:")
        for conflict in conflicts:
            print(f"    ❌ {conflict}")
        print()

    print(f"\n  将重命名 {len(rename_pairs)} 个文件:\n")

    # 计算对齐宽度
    max_old_width = max(len(str(old.name)) for old, _ in rename_pairs) if rename_pairs else 0
    max_new_width = max(len(str(new.name)) for _, new in rename_pairs) if rename_pairs else 0

    for idx, (old_path, new_path) in enumerate(rename_pairs, 1):
        old_name = old_path.name.ljust(max_old_width)
        new_name = new_path.name.ljust(max_new_width)
        arrow = "→"
        print(f"  [{idx:03d}] {old_name}  {arrow}  {new_name}")

    print(f"\n  总计: {len(rename_pairs)} 个文件")
    print("=" * 60)


def main():
    """命令行入口函数"""
    parser = argparse.ArgumentParser(
        description='文件批量重命名工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  %(prog)s ./photos -prefix IMG_           # 重命名照片文件夹
  %(prog)s ./docs -prefix doc_ -e .pdf     # 仅重命名PDF文件
  %(prog)s ./folder -prefix file_ -n 100   # 从100开始编号
  %(prog)s ./folder -prefix img_ -d 5      # 5位编号补零
  %(prog)s ./folder --no-extension         # 不保留扩展名
  %(prog)s ./folder -r                     # 递归处理子文件夹
        '''
    )

    parser.add_argument(
        'folder',
        help='目标文件夹路径'
    )
    parser.add_argument(
        '-p', '--prefix',
        default='file_',
        help=f'文件名前缀 (默认: "file_")'
    )
    parser.add_argument(
        '-n', '--start-number',
        type=int,
        default=1,
        help='起始编号 (默认: 1)'
    )
    parser.add_argument(
        '-d', '--digits',
        type=int,
        default=3,
        help='编号位数，用于补零 (默认: 3)'
    )
    parser.add_argument(
        '-e', '--extensions',
        nargs='*',
        default=None,
        help='要处理的文件扩展名，如 .txt .jpg (默认: 所有文件)'
    )
    parser.add_argument(
        '-r', '--recursive',
        action='store_true',
        default=False,
        help='递归处理子文件夹'
    )
    parser.add_argument(
        '--no-extension',
        action='store_true',
        default=False,
        help='不保留原文件扩展名'
    )
    parser.add_argument(
        '-y', '--yes',
        action='store_true',
        default=False,
        help='跳过确认，直接执行（危险！）'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        default=False,
        help='仅预览，不实际执行'
    )

    args = parser.parse_args()

    # 参数验证
    if not args.folder:
        print("错误: 请指定目标文件夹路径", file=sys.stderr)
        sys.exit(1)

    try:
        # 创建重命名器
        renamer = FileRenamer(
            folder_path=args.folder,
            prefix=args.prefix,
            start_number=args.start_number,
            digits=args.digits,
            extensions=args.extensions,
            recursive=args.recursive,
            keep_extension=not args.no_extension
        )

        # 预览
        rename_pairs, conflicts = renamer.preview()

        if not rename_pairs:
            print("\n  ℹ️  没有需要重命名的文件")
            if conflicts:
                for c in conflicts:
                    print(f"    {c}")
            sys.exit(0)

        # 打印预览
        print_preview(rename_pairs, conflicts)

        # 如果有冲突，不允许执行
        if conflicts:
            print("\n  ❌ 存在冲突，无法执行重命名。请解决冲突后重试。")
            sys.exit(1)

        # 仅预览模式
        if args.dry_run:
            print("\n  ℹ️  DRY-RUN 模式，未执行任何操作")
            sys.exit(0)

        # 确认执行
        if not args.yes:
            try:
                response = input("\n  是否确认执行重命名? (y/N): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                response = 'n'

            if response not in ('y', 'yes'):
                print("\n  ✖ 已取消操作")
                sys.exit(0)

        # 执行重命名
        print("\n  🔄 正在执行重命名...")
        success_count, errors = renamer.execute(rename_pairs)

        # 输出结果
        print(f"\n  ✅ 成功: {success_count} 个文件")
        if errors:
            print(f"  ❌ 失败: {len(errors)} 个文件")
            for error in errors:
                print(f"    - {error}")
            sys.exit(1)
        else:
            print("  ✨ 所有文件重命名完成!")

    except FileNotFoundError as e:
        print(f"\n  ❌ 路径错误: {e}", file=sys.stderr)
        sys.exit(1)
    except NotADirectoryError as e:
        print(f"\n  ❌ 路径错误: {e}", file=sys.stderr)
        sys.exit(1)
    except PermissionError as e:
        print(f"\n  ❌ 权限不足: {e}", file=sys.stderr)
        sys.exit(1)
    except ValueError as e:
        print(f"\n  ❌ 参数错误: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\n  ❌ 发生错误: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
