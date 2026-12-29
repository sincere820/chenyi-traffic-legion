# 本机FFmpeg9兼容补丁1

基线：sincere820/chenyi-traffic-legion 提交 a7d99e0c14b1f6183dc931c8f8972d4c92c9810e，chenyi-editing v2.5.6。

发现：仓库自带离线测试在本机FFmpeg9因 Unrecognized option filter_complex_script 失败。

修复：natural_pause_cut.run 仅在该特定参数解析错误时，将旧参数替换为现代 -/filter_complex 后重试。旧FFmpeg正常执行不变，文件路径与-n不覆盖约束保持不变。不是改变去气口阈值、放宽验收或跳过错误。原始GitHub暂存包不修改，源码克隆保留可审的本地差异，并同步两处安装副本及旧兼容入口。

验证：执行独立生成的固定频率测试信号与色块视频回归，不使用用户原片，不写台账、不连飞书、不消耗数字人额度。结果见 chenyi-traffic-legion-sync/validation；合成测试不能证明真人听感或飞书端到端链路通过。
