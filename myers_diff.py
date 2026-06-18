from typing import List, Tuple, Dict, Optional


class DiffOp:
    EQUAL = 'equal'
    INSERT = 'insert'
    DELETE = 'delete'
    REPLACE = 'replace'


class DiffHunk:
    __slots__ = ('op', 'old_start', 'old_end', 'new_start', 'new_end', 'old_lines', 'new_lines')

    def __init__(self, op: str, old_start: int, old_end: int, new_start: int, new_end: int,
                 old_lines: List[str], new_lines: List[str]):
        self.op = op
        self.old_start = old_start
        self.old_end = old_end
        self.new_start = new_start
        self.new_end = new_end
        self.old_lines = old_lines
        self.new_lines = new_lines

    def __repr__(self) -> str:
        return (f"DiffHunk(op={self.op}, "
                f"old=[{self.old_start},{self.old_end}), new=[{self.new_start},{self.new_end}))")


def myers_diff(a: List[str], b: List[str]) -> List[DiffHunk]:
    """Myers diff 算法：计算从 a 到 b 的最短编辑脚本。
    返回一组 DiffHunk，描述连续的相等、插入、删除或替换块。"""
    n = len(a)
    m = len(b)
    max_ = n + m

    if max_ == 0:
        return []

    v: Dict[int, int] = {1: 0}
    trace: List[Dict[int, int]] = []

    found = False
    for d in range(max_ + 1):
        trace.append(v.copy())
        for k in range(-d, d + 1, 2):
            if k == -d or (k != d and v.get(k - 1, -1) < v.get(k + 1, -1)):
                x = v.get(k + 1, 0)
            else:
                x = v.get(k - 1, 0) + 1
            y = x - k
            while x < n and y < m and a[x] == b[y]:
                x += 1
                y += 1
            v[k] = x
            if x >= n and y >= m:
                found = True
                break
        if found:
            break

    ops: List[Tuple[str, int, int]] = []
    x, y = n, m
    for d in range(len(trace) - 1, -1, -1):
        v_prev = trace[d]
        k = x - y
        if k == -d or (k != d and v_prev.get(k - 1, -1) < v_prev.get(k + 1, -1)):
            prev_k = k + 1
        else:
            prev_k = k - 1
        prev_x = v_prev.get(prev_k, 0)
        prev_y = prev_x - prev_k
        while x > prev_x and y > prev_y:
            ops.append((DiffOp.EQUAL, x - 1, y - 1))
            x -= 1
            y -= 1
        if d > 0:
            if x == prev_x:
                ops.append((DiffOp.INSERT, x, y - 1))
            else:
                ops.append((DiffOp.DELETE, x - 1, y))
        x, y = prev_x, prev_y

    ops.reverse()
    return _coalesce_ops(ops, a, b)


def _coalesce_ops(ops: List[Tuple[str, int, int]], a: List[str], b: List[str]) -> List[DiffHunk]:
    """将单独的编辑操作合并为连续的块。"""
    hunks: List[DiffHunk] = []
    i = 0
    while i < len(ops):
        op, oi, ni = ops[i]
        start_oi, start_ni = oi, ni
        end_oi, end_ni = oi + 1, ni + 1
        if op == DiffOp.DELETE:
            end_ni = ni
        elif op == DiffOp.INSERT:
            end_oi = oi

        j = i + 1
        while j < len(ops):
            next_op, no, nn = ops[j]
            if op == DiffOp.EQUAL and next_op == DiffOp.EQUAL:
                end_oi, end_ni = no + 1, nn + 1
                j += 1
            elif op in (DiffOp.DELETE, DiffOp.INSERT) and next_op in (DiffOp.DELETE, DiffOp.INSERT):
                if next_op == DiffOp.DELETE:
                    end_oi, end_ni = no + 1, nn
                else:
                    end_oi, end_ni = no, nn + 1
                if op == DiffOp.DELETE and next_op == DiffOp.INSERT:
                    op = DiffOp.REPLACE
                elif op == DiffOp.INSERT and next_op == DiffOp.DELETE:
                    op = DiffOp.REPLACE
                j += 1
            else:
                break
        i = j

        old_lines = a[start_oi:end_oi] if op != DiffOp.INSERT else []
        new_lines = b[start_ni:end_ni] if op != DiffOp.DELETE else []
        hunks.append(DiffHunk(op, start_oi, end_oi, start_ni, end_ni, old_lines, new_lines))
    return hunks
