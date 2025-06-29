import os
import shutil
import subprocess

def clean_build():
    """清理构建文件夹"""
    dirs_to_clean = ['build', 'dist']
    for dir_name in dirs_to_clean:
        if os.path.exists(dir_name):
            shutil.rmtree(dir_name)
    if os.path.exists('meeting_assistant.spec'):
        os.remove('meeting_assistant.spec')

def build_app():
    """构建应用"""
    # 清理旧的构建文件
    clean_build()
    
    # 使用优化后的命令构建
    cmd = [
        'pyinstaller',
        '--noconfirm',
        '--clean',
        '--windowed',
        '--onefile',
        '--exclude-module', 'matplotlib',
        '--exclude-module', 'PIL',
        '--exclude-module', 'scipy',
        '--exclude-module', 'pandas',
        '--exclude-module', 'tkinter.test',
        '--exclude-module', 'unittest',
        '--exclude-module', 'test',
        '--exclude-module', 'pydoc',
        '--exclude-module', 'doctest',
        '--add-data', 'templates;templates',  # Windows使用分号
        '--optimize', '0',
        '--name', 'meeting_assistant',
        'meeting_assistant.py'
    ]
    
    # 执行构建命令
    subprocess.run(cmd, check=True)
    
    print("构建完成！")

if __name__ == '__main__':
    build_app() 