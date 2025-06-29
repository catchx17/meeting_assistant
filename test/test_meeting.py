import tkinter as tk
from meeting_assistant import MeetingAssistant

def test_meeting_summary():
    # 创建主窗口
    root = tk.Tk()
    app = MeetingAssistant(root)
    
    # 示例会议文本
    sample_text = """[说话人1] 各位同事下午好，今天我们召开生产计划部的周例会。
[说话人2] 好的，我先汇报一下本周的生产情况。本周我们完成了80%的生产计划，主要原因是原材料供应延迟。
[说话人1] 这个情况需要及时解决，物流部那边怎么说？
[说话人3] 我们已经在协调新的供应商，预计下周可以恢复正常供应。
[说话人1] 好的，那生产计划部需要调整一下下周的生产安排。
[说话人2] 我们已经做了相应的调整，确保不会影响整体进度。
[说话人1] 另外，关于新产品的试产情况如何？
[说话人2] 新产品试产进展顺利，已经完成了第一批样品的生产。
[说话人1] 很好，请继续跟进，确保质量达标。
[说话人3] 我们物流部会配合做好新产品的运输保障。
[说话人1] 好的，今天的会议就到这里，散会。"""

    # 将示例文本插入到转录文本区域
    app.transcription_text.delete(1.0, tk.END)
    app.transcription_text.insert(tk.END, sample_text)
    
    # 启用生成纪要按钮
    app.summary_button.config(state='normal')
    
    # 运行主循环
    root.mainloop()

if __name__ == "__main__":
    test_meeting_summary() 