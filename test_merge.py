import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from __init__ import merge_texts, three_way_merge


def to_lines(s: str):
    return s.split('\n') if s else []


class TestThreeWayMerge(unittest.TestCase):
    """三方合并引擎完整测试。"""

    # ── 基础场景 ────────────────────────────────────────

    def test_both_unchanged(self):
        """双方均未修改：原样返回。"""
        a = "line1\nline2\nline3"
        r = merge_texts(a, a, a)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], a)

    def test_only_ours_changed_non_overlapping(self):
        """只有我们修改，他们不变。"""
        a = "a\nb\nc"
        o = "a\nX\nc"
        t = "a\nb\nc"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "a\nX\nc")

    def test_only_theirs_changed_non_overlapping(self):
        """只有他们修改，我们不变。"""
        a = "a\nb\nc"
        o = "a\nb\nc"
        t = "a\nY\nc"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "a\nY\nc")

    def test_non_overlapping_changes(self):
        """双方修改不重叠区域：自动合并。"""
        a = "a\nb\nc\nd\ne"
        o = "A\nb\nc\nd\ne"
        t = "a\nb\nc\nd\nE"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "A\nb\nc\nd\nE")

    # ── 插入/删除场景 ──────────────────────────────────

    def test_ours_insert_beginning(self):
        """我们在开头插入。"""
        a = "b\nc"
        o = "A\nb\nc"
        t = "b\nc"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "A\nb\nc")

    def test_theirs_insert_end(self):
        """他们在末尾插入。"""
        a = "a\nb"
        o = "a\nb"
        t = "a\nb\nC"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "a\nb\nC")

    def test_both_insert_different_places(self):
        """双方在不同位置插入。"""
        a = "a\nb\nc"
        o = "A\na\nb\nc"
        t = "a\nb\nc\nC"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "A\na\nb\nc\nC")

    def test_ours_delete_middle(self):
        """我们删除中间行。"""
        a = "a\nb\nc"
        o = "a\nc"
        t = "a\nb\nc"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "a\nc")

    def test_theirs_delete_middle(self):
        """他们删除中间行。"""
        a = "a\nb\nc"
        o = "a\nb\nc"
        t = "a\nc"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "a\nc")

    def test_both_delete_same_line(self):
        """双方都删除同一行。"""
        a = "a\nb\nc"
        o = "a\nc"
        t = "a\nc"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "a\nc")

    def test_non_overlapping_deletes(self):
        """双方删除不同行。"""
        a = "a\nb\nc\nd\ne"
        o = "b\nc\nd\ne"
        t = "a\nb\nc\nd"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "b\nc\nd")

    # ── 冲突场景 ───────────────────────────────────────

    def test_same_line_modify_conflict(self):
        """双方修改同一行：冲突。"""
        a = "a\nb\nc"
        o = "a\nX\nc"
        t = "a\nY\nc"
        r = merge_texts(a, o, t)
        self.assertTrue(r['has_conflicts'])
        self.assertEqual(r['conflict_count'], 1)
        self.assertIn('<<<<<<< ours', r['text'])
        self.assertIn('=======', r['text'])
        self.assertIn('>>>>>>> theirs', r['text'])
        self.assertIn('X', r['text'])
        self.assertIn('Y', r['text'])

    def test_adjacent_changes_conflict(self):
        """双方修改相邻行：视为冲突。"""
        a = "a\nb\nc\nd"
        o = "a\nB\nC\nd"
        t = "a\nb\nc\nD"
        r = merge_texts(a, o, t)
        self.assertTrue(r['has_conflicts'])
        self.assertGreaterEqual(r['conflict_count'], 1)

    def test_same_insert_location_conflict(self):
        """双方在同一位置插入：冲突。"""
        a = "a\nb"
        o = "a\nX1\nX2\nb"
        t = "a\nY1\nb"
        r = merge_texts(a, o, t)
        self.assertTrue(r['has_conflicts'])
        self.assertIn('X1', r['text'])
        self.assertIn('Y1', r['text'])

    # ── 删改冲突 ───────────────────────────────────────

    def test_delete_modify_ours_delete(self):
        """删改冲突：我们删除，他们修改。"""
        a = "a\nb\nc"
        o = "a\nc"
        t = "a\nB\nc"
        r = merge_texts(a, o, t)
        self.assertTrue(r['has_conflicts'])
        self.assertEqual(r['conflict_count'], 1)
        cb = r['conflicts'][0]
        self.assertTrue(cb.is_delete_modify)
        self.assertEqual(cb.delete_side, 'ours')
        self.assertIn('<<<<<<< ours', r['text'])
        self.assertIn('=======', r['text'])
        self.assertIn('B', r['text'])

    def test_delete_modify_theirs_delete(self):
        """删改冲突：他们删除，我们修改。"""
        a = "a\nb\nc"
        o = "a\nB\nc"
        t = "a\nc"
        r = merge_texts(a, o, t)
        self.assertTrue(r['has_conflicts'])
        self.assertEqual(r['conflict_count'], 1)
        cb = r['conflicts'][0]
        self.assertTrue(cb.is_delete_modify)
        self.assertEqual(cb.delete_side, 'theirs')
        self.assertIn('B', r['text'])

    # ── 相同修改（无冲突） ──────────────────────────────

    def test_same_modification_no_conflict(self):
        """双方做出完全相同的修改：无冲突。"""
        a = "a\nb\nc"
        o = "a\nNEW\nc"
        t = "a\nNEW\nc"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "a\nNEW\nc")

    def test_same_insertion_no_conflict(self):
        """双方插入相同内容：无冲突。"""
        a = "a\nb"
        o = "a\nNEW\nb"
        t = "a\nNEW\nb"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "a\nNEW\nb")

    # ── 冲突最小化 ─────────────────────────────────────

    def test_conflict_minimization_prefix_suffix(self):
        """冲突最小化：剥离公共前后缀。"""
        a = "a\nb\nc\nd\ne"
        o = "PREFIX\nA\nB\nC\nSUFFIX"
        t = "PREFIX\nX\nY\nZ\nSUFFIX"
        r_min = merge_texts(a, o, t, minimize_conflicts=True)
        r_nomin = merge_texts(a, o, t, minimize_conflicts=False)
        self.assertTrue(r_min['has_conflicts'])
        lines_min = r_min['lines']
        marker_idx = lines_min.index('<<<<<<< ours')
        sep_idx = lines_min.index('=======')
        end_idx = lines_min.index('>>>>>>> theirs')
        ours_core = lines_min[marker_idx + 1:sep_idx]
        theirs_core = lines_min[sep_idx + 1:end_idx]
        self.assertNotIn('PREFIX', ours_core)
        self.assertNotIn('SUFFIX', ours_core)
        self.assertIn('A', ours_core)
        self.assertIn('X', theirs_core)
        self.assertLess(len('\n'.join(lines_min)), len(r_nomin['text']))

    def test_conflict_minimization_identical_outer(self):
        """前后全相同，中间不同：只标记中间。"""
        a = "head\nbody\ntail"
        o = "head\nOURS\ntail"
        t = "head\nTHEIRS\ntail"
        r = merge_texts(a, o, t, minimize_conflicts=True)
        self.assertTrue(r['has_conflicts'])
        lines = r['lines']
        h_idx = lines.index('head')
        marker_idx = lines.index('<<<<<<< ours')
        sep_idx = lines.index('=======')
        end_idx = lines.index('>>>>>>> theirs')
        t_idx = lines.index('tail')
        self.assertLess(h_idx, marker_idx)
        self.assertLess(marker_idx, sep_idx)
        self.assertLess(sep_idx, end_idx)
        self.assertLess(end_idx, t_idx)
        self.assertEqual(lines[marker_idx + 1:sep_idx], ['OURS'])
        self.assertEqual(lines[sep_idx + 1:end_idx], ['THEIRS'])

    # ── 复杂场景 ───────────────────────────────────────

    def test_multiple_conflicts(self):
        """多个独立冲突（修改了同一行但内容不同）。"""
        a = "a\nb\nc\nd\ne\nf\ng\nh\ni"
        o = "A\nb\nc\nD\ne\nf\nG\nh\ni"
        t = "X\nb\nc\nY\ne\nf\nZ\nh\ni"
        r = merge_texts(a, o, t)
        self.assertTrue(r['has_conflicts'])
        self.assertEqual(r['conflict_count'], 3)
        self.assertIn('A', r['text'])
        self.assertIn('X', r['text'])
        self.assertIn('D', r['text'])
        self.assertIn('Y', r['text'])
        self.assertIn('G', r['text'])
        self.assertIn('Z', r['text'])

    def test_mixed_conflict_and_merge(self):
        """混合：有冲突也有自动合并。"""
        a = "a\nb\nc\nd\ne\nf"
        o = "A\nb\nX\nd\ne\nF"
        t = "a\nb\nc\nY\ne\nF"
        r = merge_texts(a, o, t)
        self.assertTrue(r['has_conflicts'])
        self.assertIn('A', r['text'])
        self.assertIn('Y', r['text'])
        self.assertIn('F', r['text'])

    def test_empty_ancestor(self):
        """祖先为空：双方都全新，若内容不同则冲突。"""
        a = ""
        o = "hello"
        t = "world"
        r = merge_texts(a, o, t)
        self.assertTrue(r['has_conflicts'])
        self.assertIn('hello', r['text'])
        self.assertIn('world', r['text'])

    def test_ancestor_both_identical_to_new(self):
        """祖先空，双方相同：无冲突。"""
        a = ""
        o = "only_one"
        t = "only_one"
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        self.assertEqual(r['text'], "only_one")

    def test_large_scale_multichange(self):
        """较大规模的多段修改。"""
        a = "\n".join(f"line{i}" for i in range(1, 21))
        o_lines = a.split('\n')
        t_lines = a.split('\n')
        o_lines[2] = "OURS_3"
        o_lines[9] = "OURS_10"
        t_lines[5] = "THEIRS_6"
        t_lines[15] = "THEIRS_16"
        o = "\n".join(o_lines)
        t = "\n".join(t_lines)
        r = merge_texts(a, o, t)
        self.assertFalse(r['has_conflicts'])
        res_lines = r['text'].split('\n')
        self.assertEqual(res_lines[2], "OURS_3")
        self.assertEqual(res_lines[9], "OURS_10")
        self.assertEqual(res_lines[5], "THEIRS_6")
        self.assertEqual(res_lines[15], "THEIRS_16")

    def test_custom_markers(self):
        """自定义冲突标记。"""
        a = "a\nb\nc"
        o = "a\nX\nc"
        t = "a\nY\nc"
        r = merge_texts(
            a, o, t,
            marker_ours='<<<< ours custom',
            marker_sep='---- separator ----',
            marker_theirs='>>>> theirs custom',
        )
        self.assertTrue(r['has_conflicts'])
        self.assertIn('<<<< ours custom', r['text'])
        self.assertIn('---- separator ----', r['text'])
        self.assertIn('>>>> theirs custom', r['text'])

    # ── Myers diff 自身的验证 ─────────────────────────

    def test_myers_diff_basic(self):
        from myers_diff import myers_diff, DiffOp
        a = ["a", "b", "c"]
        b = ["a", "X", "c"]
        hunks = myers_diff(a, b)
        ops = [h.op for h in hunks]
        self.assertIn(DiffOp.REPLACE, ops)

    def test_myers_diff_equal(self):
        from myers_diff import myers_diff, DiffOp
        a = ["a", "b"]
        hunks = myers_diff(a, a)
        self.assertEqual(len(hunks), 1)
        self.assertEqual(hunks[0].op, DiffOp.EQUAL)

    def test_myers_diff_insert(self):
        from myers_diff import myers_diff, DiffOp
        a = ["a"]
        b = ["a", "b", "c"]
        hunks = myers_diff(a, b)
        ops = [h.op for h in hunks]
        self.assertIn(DiffOp.INSERT, ops)

    def test_myers_diff_delete(self):
        from myers_diff import myers_diff, DiffOp
        a = ["a", "b", "c"]
        b = ["a"]
        hunks = myers_diff(a, b)
        ops = [h.op for h in hunks]
        self.assertIn(DiffOp.DELETE, ops)


def run_tests():
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestThreeWayMerge)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return result.wasSuccessful()


if __name__ == '__main__':
    ok = run_tests()
    sys.exit(0 if ok else 1)
