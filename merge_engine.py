from dataclasses import dataclass, field
from typing import List, Tuple, Optional

from myers_diff import myers_diff, DiffHunk, DiffOp


@dataclass
class ConflictBlock:
    """表示一个冲突块。"""
    ancestor_start: int
    ancestor_end: int
    ours_start: int
    ours_end: int
    theirs_start: int
    theirs_end: int
    ancestor_lines: List[str]
    ours_lines: List[str]
    theirs_lines: List[str]
    is_delete_modify: bool = False
    delete_side: Optional[str] = None


@dataclass
class MergeResult:
    """三方合并结果。"""
    lines: List[str] = field(default_factory=list)
    has_conflicts: bool = False
    conflicts: List[ConflictBlock] = field(default_factory=list)
    conflict_count: int = 0


@dataclass
class _Span:
    """表示对祖先文本的一个操作区间。
    对于 INSERT: start == end（表示插入在该位置之前）
    对于 DELETE/REPLACE: start < end（表示影响该段祖先范围）
    """
    side: str
    start: int
    end: int
    hunk: DiffHunk


def _build_spans(hunks: List[DiffHunk], side: str) -> List[_Span]:
    spans: List[_Span] = []
    for h in hunks:
        if h.op != DiffOp.EQUAL:
            spans.append(_Span(side=side, start=h.old_start, end=h.old_end, hunk=h))
    return spans


def _spans_conflict(a: _Span, b: _Span) -> bool:
    """判断两个 span 是否冲突（重叠或相邻，包括同位置插入）。

    冲突判定: 区间 [a.start, a.end) 与 [b.start, b.end)
    - 有任何重叠 (a.start < b.end and b.start < a.end) → 冲突
    - 恰好相邻 (a.end == b.start or b.end == a.start) → 冲突
      理由: 相邻的修改在语义上影响同一上下文，属于"同一区域的修改"
    - 两个 INSERT 在同一位置 (a.start==a.end==b.start==b.end) → 冲突
    """
    a_is_insert = (a.start == a.end)
    b_is_insert = (b.start == b.end)

    if a_is_insert and b_is_insert:
        return a.start == b.start

    if a_is_insert:
        return b.start <= a.start <= b.end

    if b_is_insert:
        return a.start <= b.start <= a.end

    overlapping = a.start < b.end and b.start < a.end
    adjacent = a.end == b.start or b.end == a.start
    return overlapping or adjacent


def _merge_overlapping_spans(
    spans_a: List[_Span], spans_b: List[_Span]
) -> List[Tuple[Optional[_Span], Optional[_Span], int, int]]:
    """合并两个分支的 span，返回 (ours, theirs, a_start, a_end) 四元组。

    算法: 双指针扫描，遇到冲突就聚合所有连成一片的冲突 spans。
    """
    result: List[Tuple[Optional[_Span], Optional[_Span], int, int]] = []
    i, j = 0, 0
    len_a, len_b = len(spans_a), len(spans_b)

    while i < len_a and j < len_b:
        sa, sb = spans_a[i], spans_b[j]

        if not _spans_conflict(sa, sb):
            if (sa.end if sa.start != sa.end else sa.start) <= (sb.start if sb.start != sb.end else sb.start):
                a_s, a_e = sa.start, sa.end
                if a_s == a_e:
                    a_e = a_s
                result.append((sa, None, a_s, a_e))
                i += 1
            else:
                a_s, a_e = sb.start, sb.end
                if a_s == a_e:
                    a_e = a_s
                result.append((None, sb, a_s, a_e))
                j += 1
            continue

        cluster_ours: List[_Span] = [sa]
        cluster_theirs: List[_Span] = [sb]
        i += 1
        j += 1

        while True:
            expanded = False

            while i < len_a:
                candidate = spans_a[i]
                if any(_spans_conflict(candidate, t) for t in cluster_theirs) or \
                   any(_spans_conflict(candidate, o) for o in cluster_ours):
                    cluster_ours.append(candidate)
                    i += 1
                    expanded = True
                else:
                    break

            while j < len_b:
                candidate = spans_b[j]
                if any(_spans_conflict(candidate, o) for o in cluster_ours) or \
                   any(_spans_conflict(candidate, t) for t in cluster_theirs):
                    cluster_theirs.append(candidate)
                    j += 1
                    expanded = True
                else:
                    break

            if not expanded:
                break

        merged_ours = _merge_spans_to_single(cluster_ours, 'ours')
        merged_theirs = _merge_spans_to_single(cluster_theirs, 'theirs')

        c_start = min(merged_ours.start, merged_theirs.start)
        c_end = max(merged_ours.end, merged_theirs.end)
        result.append((merged_ours, merged_theirs, c_start, c_end))

    while i < len_a:
        sa = spans_a[i]
        result.append((sa, None, sa.start, sa.end))
        i += 1
    while j < len_b:
        sb = spans_b[j]
        result.append((None, sb, sb.start, sb.end))
        j += 1

    return result


def _merge_spans_to_single(spans: List[_Span], side: str) -> _Span:
    """将同一侧连成一片的多个 spans 合并为一个，聚合 new_lines。

    关键: 按 new_start 排序后直接拼接 new_lines，保持它们在新文本中的顺序。
    """
    if len(spans) == 1:
        return spans[0]

    sorted_spans = sorted(spans, key=lambda s: (s.hunk.new_start, s.hunk.new_end))

    old_start = min(s.start for s in spans)
    old_end = max(s.end for s in spans)
    new_start = min(s.hunk.new_start for s in spans)
    new_end = max(s.hunk.new_end for s in spans)

    new_lines: List[str] = []
    for s in sorted_spans:
        new_lines.extend(s.hunk.new_lines)

    old_lines_placeholder: List[str] = []
    merged_hunk = DiffHunk(
        op='replace',
        old_start=old_start, old_end=old_end,
        new_start=new_start, new_end=new_end,
        old_lines=old_lines_placeholder,
        new_lines=new_lines,
    )
    return _Span(side=side, start=old_start, end=old_end, hunk=merged_hunk)


def three_way_merge(
    ancestor: List[str],
    ours: List[str],
    theirs: List[str],
    marker_ours: str = '<<<<<<< ours',
    marker_sep: str = '=======',
    marker_theirs: str = '>>>>>>> theirs',
    minimize_conflicts: bool = True,
) -> MergeResult:
    """基于行的三方合并算法。

    算法流程:
    1. Myers diff 分别计算 ancestor→ours 和 ancestor→theirs
    2. 提取非 EQUAL 的 spans
    3. 按祖先位置配对 spans，冲突（重叠/相邻/同位置插入）的聚合到一起
    4. 扫描生成合并输出:
       - 只有一方修改的 → 自动采纳
       - 双方都改但相同 → 采纳一次
       - 双方修改不同 → 标记冲突
    """
    hunks_ours = myers_diff(ancestor, ours)
    hunks_theirs = myers_diff(ancestor, theirs)

    spans_ours = _build_spans(hunks_ours, 'ours')
    spans_theirs = _build_spans(hunks_theirs, 'theirs')

    segments = _merge_overlapping_spans(spans_ours, spans_theirs)

    result = MergeResult()
    output: List[str] = []
    anc_ptr = 0

    for seg_ours, seg_theirs, a_start, a_end in segments:

        if a_start > anc_ptr:
            output.extend(ancestor[anc_ptr:a_start])

        if seg_ours is None:
            th = seg_theirs.hunk
            output.extend(th.new_lines)
        elif seg_theirs is None:
            ou = seg_ours.hunk
            output.extend(ou.new_lines)
        else:
            conflict_res = _resolve_conflict(
                seg_ours, seg_theirs,
                marker_ours, marker_sep, marker_theirs,
                minimize_conflicts,
            )
            output.extend(conflict_res['output'])
            if conflict_res['has_conflict']:
                result.has_conflicts = True
                result.conflict_count += 1
                cb = ConflictBlock(
                    ancestor_start=a_start,
                    ancestor_end=a_end,
                    ours_start=seg_ours.hunk.new_start,
                    ours_end=seg_ours.hunk.new_end,
                    theirs_start=seg_theirs.hunk.new_start,
                    theirs_end=seg_theirs.hunk.new_end,
                    ancestor_lines=ancestor[a_start:a_end],
                    ours_lines=list(seg_ours.hunk.new_lines),
                    theirs_lines=list(seg_theirs.hunk.new_lines),
                    is_delete_modify=conflict_res.get('is_delete_modify', False),
                    delete_side=conflict_res.get('delete_side', None),
                )
                result.conflicts.append(cb)

        anc_ptr = a_end

    if anc_ptr < len(ancestor):
        output.extend(ancestor[anc_ptr:])

    result.lines = output
    return result


def _resolve_conflict(
    span_ours: _Span,
    span_theirs: _Span,
    marker_ours: str,
    marker_sep: str,
    marker_theirs: str,
    minimize: bool,
) -> dict:
    """判定重叠的两个 span 是否真是冲突，并生成输出。"""
    ho = span_ours.hunk
    ht = span_theirs.hunk

    if ho.new_lines == ht.new_lines:
        return {'output': list(ho.new_lines), 'has_conflict': False}

    is_delete_modify = False
    delete_side = None

    ours_is_delete = len(ho.new_lines) == 0
    theirs_is_delete = len(ht.new_lines) == 0

    if ours_is_delete and not theirs_is_delete:
        is_delete_modify = True
        delete_side = 'ours'
    elif theirs_is_delete and not ours_is_delete:
        is_delete_modify = True
        delete_side = 'theirs'

    if minimize:
        return _minimize_conflict_output(
            ho.new_lines, ht.new_lines,
            marker_ours, marker_sep, marker_theirs,
            is_delete_modify, delete_side,
        )

    output = [marker_ours]
    output.extend(ho.new_lines)
    output.append(marker_sep)
    output.extend(ht.new_lines)
    output.append(marker_theirs)
    return {'output': output, 'has_conflict': True,
            'is_delete_modify': is_delete_modify, 'delete_side': delete_side}


def _minimize_conflict_output(
    ours_lines: List[str],
    theirs_lines: List[str],
    marker_ours: str,
    marker_sep: str,
    marker_theirs: str,
    is_delete_modify: bool,
    delete_side: Optional[str],
) -> dict:
    """最小化冲突: 剥离公共前缀/后缀，只标记真正不同的核心部分。"""

    common_prefix: List[str] = []
    common_suffix: List[str] = []

    n = min(len(ours_lines), len(theirs_lines))
    prefix_end = 0
    while prefix_end < n and ours_lines[prefix_end] == theirs_lines[prefix_end]:
        common_prefix.append(ours_lines[prefix_end])
        prefix_end += 1

    remaining_o = len(ours_lines) - prefix_end
    remaining_t = len(theirs_lines) - prefix_end
    m = min(remaining_o, remaining_t)
    suffix_count = 0
    while suffix_count < m and ours_lines[-(suffix_count + 1)] == theirs_lines[-(suffix_count + 1)]:
        suffix_count += 1

    if suffix_count > 0:
        common_suffix = ours_lines[-suffix_count:]

    if suffix_count > 0:
        our_core = ours_lines[prefix_end:-suffix_count]
        their_core = theirs_lines[prefix_end:-suffix_count]
    else:
        our_core = ours_lines[prefix_end:]
        their_core = theirs_lines[prefix_end:]

    if len(our_core) == 0 and len(their_core) == 0:
        return {'output': list(ours_lines), 'has_conflict': False}

    output: List[str] = []
    output.extend(common_prefix)
    output.append(marker_ours)
    output.extend(our_core)
    output.append(marker_sep)
    output.extend(their_core)
    output.append(marker_theirs)
    output.extend(common_suffix)

    return {'output': output, 'has_conflict': True,
            'is_delete_modify': is_delete_modify, 'delete_side': delete_side}
