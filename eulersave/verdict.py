"""判定引擎：把"应用是否已承诺成功"和"磁盘上的事实"合成一个 verdict。

这是整件作品的核心规则：
- 提交前：完整旧版 A 或完整新版 B 都算通过；
- 提交后：只接受完整新版 B，出现 A 就是持久性违约；
- 无论何时，出现"其它"或"文件消失"都算失败；
- 故障没命中目标路径：判未命中，不计入通过率。
"""
from __future__ import annotations

from enum import Enum

from .evidence import FileState


class Outcome(str, Enum):
    """应用侧的结局：是否已经告诉用户"保存成功"。"""

    SUCCESS = "success"   # 已承诺成功（API 返回成功 / UI 提示已保存）
    FAILURE = "failure"   # 明确报错
    UNKNOWN = "unknown"   # 崩溃、无响应，没有给出承诺


class Verdict(str, Enum):
    PASS_PRE_COMMIT_OLD = "pass_pre_commit_old"
    PASS_PRE_COMMIT_NEW = "pass_pre_commit_new"
    PASS_POST_COMMIT_NEW = "pass_post_commit_new"
    FAIL_DURABILITY = "fail_durability"
    FAIL_CORRUPTION = "fail_corruption"
    FAIL_LOSS = "fail_loss"
    INCONCLUSIVE = "inconclusive"

    @property
    def passed(self) -> bool:
        return self in {
            Verdict.PASS_PRE_COMMIT_OLD,
            Verdict.PASS_PRE_COMMIT_NEW,
            Verdict.PASS_POST_COMMIT_NEW,
        }

    @property
    def failed(self) -> bool:
        return self.value.startswith("fail_")


def classify(outcome: Outcome, state: FileState, hit: bool = True) -> Verdict:
    """依据提交时刻与文件事实给出判定。

    hit=False 表示注入没有落到目标文件的保存路径上，结果没有解释力。
    """
    if not hit:
        return Verdict.INCONCLUSIVE

    if state is FileState.MISSING:
        return Verdict.FAIL_LOSS
    if state is FileState.OTHER:
        return Verdict.FAIL_CORRUPTION

    committed = outcome is Outcome.SUCCESS
    if committed:
        # 已经承诺成功：磁盘上必须已经是新版
        if state is FileState.NEW:
            return Verdict.PASS_POST_COMMIT_NEW
        return Verdict.FAIL_DURABILITY

    # 尚未承诺（报错或崩溃）：旧版完整或新版完整都可接受
    if state is FileState.OLD:
        return Verdict.PASS_PRE_COMMIT_OLD
    return Verdict.PASS_PRE_COMMIT_NEW
