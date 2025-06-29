import os
import sys
import docx
from datetime import datetime
import unittest

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class TestDocxGeneration(unittest.TestCase):
    def setUp(self):
        """测试前的设置"""
        self.test_data = {
            "title": "测试会议纪要",
            "meeting_content": "这是一段测试的会议内容。\n包含多行文本。\n用于测试文档生成。",
            "meeting_summary": "这是会议总结。\n1. 第一点\n2. 第二点"
        }
        
        # 确保templates目录存在
        self.templates_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates")
        os.makedirs(self.templates_dir, exist_ok=True)
        
        # 创建测试用的模板文件
        self.create_test_template()
        
    def create_test_template(self):
        """创建测试用的文档模板"""
        doc = docx.Document()
        
        # 添加标题
        doc.add_heading("title", level=1)
        
        # 添加会议时间
        doc.add_paragraph("会议时间：meeting_date")
        
        # 添加会议内容
        doc.add_heading("会议内容", level=2)
        doc.add_paragraph("meeting_content")
        
        # 添加会议总结
        doc.add_heading("会议总结", level=2)
        doc.add_paragraph("meeting_summary")
        
        # 保存模板
        template_path = os.path.join(self.templates_dir, "测试部门.docx")
        doc.save(template_path)
        
    def test_docx_generation(self):
        """测试文档生成"""
        try:
            # 生成测试文件路径
            output_path = os.path.join(
                os.path.dirname(__file__),
                f"测试部门会议纪要_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
            )
            
            # 获取模板路径
            template_path = os.path.join(self.templates_dir, "测试部门.docx")
            
            # 确保模板文件存在
            self.assertTrue(os.path.exists(template_path), "模板文件不存在")
            
            # 加载文档
            doc = docx.Document(template_path)
            
            # 获取当前时间
            meeting_date = datetime.now().strftime("%Y年%m月%d日")
            
            # 替换内容
            for para in doc.paragraphs:
                if "title" in para.text:
                    for run in para.runs:
                        if "title" in run.text:
                            run.text = run.text.replace("title", self.test_data["title"])
                
                if "meeting_content" in para.text:
                    for run in para.runs:
                        if "meeting_content" in run.text:
                            run.text = run.text.replace("meeting_content", self.test_data["meeting_content"])
                
                if "meeting_summary" in para.text:
                    for run in para.runs:
                        if "meeting_summary" in run.text:
                            run.text = run.text.replace("meeting_summary", self.test_data["meeting_summary"])
                
                if "meeting_date" in para.text:
                    for run in para.runs:
                        if "meeting_date" in run.text:
                            run.text = run.text.replace("meeting_date", meeting_date)
            
            # 保存生成的文档
            doc.save(output_path)
            
            # 验证文件是否成功生成
            self.assertTrue(os.path.exists(output_path), "生成的文件不存在")
            
            # 验证生成的文件内容
            generated_doc = docx.Document(output_path)
            
            # 检查标题
            self.assertIn(self.test_data["title"], generated_doc.paragraphs[0].text)
            
            # 检查会议时间
            self.assertIn(meeting_date, generated_doc.paragraphs[1].text)
            
            # 检查是否包含所有必要的内容
            text_content = "\n".join(p.text for p in generated_doc.paragraphs)
            self.assertIn(self.test_data["meeting_content"], text_content)
            self.assertIn(self.test_data["meeting_summary"], text_content)
            
            print(f"\n测试成功！文件已生成：{output_path}")
            
        except Exception as e:
            self.fail(f"测试失败：{str(e)}")
        
    def tearDown(self):
        """测试后的清理"""
        # 这里可以添加清理代码，比如删除生成的测试文件
        pass

if __name__ == "__main__":
    unittest.main() 