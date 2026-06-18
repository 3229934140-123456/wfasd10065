from typing import Optional

from merge_engine import three_way_merge, MergeResult, ConflictBlock
from myers_diff import myers_diff, DiffHunk, DiffOp


__all__ = [
    'three_way_merge',
    'MergeResult',
    'ConflictBlock',
    'myers_diff',
    'DiffHunk',
    'DiffOp',
    'merge_texts',
    'merge_files',
]


def merge_texts(
    ancestor: str,
    ours: str,
    theirs: str,
    *,
    marker_ours: str = '<<<<<<< ours',
    marker_sep: str = '=======',
    marker_theirs: str = '>>>>>>> theirs',
    minimize_conflicts: bool = True,
    line_separator: str = '\n',
) -> dict:
    """更易用的文本三方合并 API。

    参数:
        ancestor: 共同祖先文本（字符串）
        ours: 我们的版本文本
        theirs: 他们的版本文本
        marker_*: 冲突标记
        minimize_conflicts: 是否最小化冲突区域
        line_separator: 行分隔符

    返回: 包含以下字段的 dict:
        - text: 合并后的文本字符串
        - has_conflicts: 是否存在冲突
        - conflict_count: 冲突数量
        - conflicts: ConflictBlock 列表
        - lines: 合并后的行列表
    """
    a_lines = ancestor.split(line_separator) if ancestor else []
    o_lines = ours.split(line_separator) if ours else []
    t_lines = theirs.split(line_separator) if theirs else []

    result = three_way_merge(
        a_lines, o_lines, t_lines,
        marker_ours=marker_ours,
        marker_sep=marker_sep,
        marker_theirs=marker_theirs,
        minimize_conflicts=minimize_conflicts,
    )

    return {
        'text': line_separator.join(result.lines),
        'has_conflicts': result.has_conflicts,
        'conflict_count': result.conflict_count,
        'conflicts': result.conflicts,
        'lines': result.lines,
        '_result': result,
    }


def merge_files(
    ancestor_path: str,
    ours_path: str,
    theirs_path: str,
    output_path: Optional[str] = None,
    *,
    encoding: str = 'utf-8',
    marker_ours: str = '<<<<<<< ours',
    marker_sep: str = '=======',
    marker_theirs: str = '>>>>>>> theirs',
    minimize_conflicts: bool = True,
) -> dict:
    """基于文件路径的三方合并。

    返回与 merge_texts 相同的 dict，若 output_path 不为 None 则写入文件。"""
    with open(ancestor_path, 'r', encoding=encoding) as f:
        ancestor = f.read()
    with open(ours_path, 'r', encoding=encoding) as f:
        ours = f.read()
    with open(theirs_path, 'r', encoding=encoding) as f:
        theirs = f.read()

    result = merge_texts(
        ancestor, ours, theirs,
        marker_ours=marker_ours,
        marker_sep=marker_sep,
        marker_theirs=marker_theirs,
        minimize_conflicts=minimize_conflicts,
    )

    if output_path:
        with open(output_path, 'w', encoding=encoding) as f:
            f.write(result['text'])
        result['output_path'] = output_path

    return result
