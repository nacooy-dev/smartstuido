-- 智能体个性化学习系统示例数据
-- 用于测试和演示系统功能

-- 关键修复：设置会话字符集，防止导入时中文乱码
SET NAMES 'utf8mb4';

-- 确保操作在正确的数据库中执行
USE intelligent_agent_db;

-- 插入用户基本信息
-- 密码 '123456' 的新哈希值 (在当前环境中生成): '$2b$12$WlMqssL5zdDzfiOzUIiuW.x9LAE6TUTdtlEBoCwo2Mjxo0W3e8Bo.'
INSERT INTO users (id, username, real_name, email, phone, gender, birth_date, hashed_password) VALUES
('user_001', 'zhangsan', '张三', 'zhangsan@example.com', '13800138001', '男', '2002-03-15', '$2b$12$WlMqssL5zdDzfiOzUIiuW.x9LAE6TUTdtlEBoCwo2Mjxo0W3e8Bo.'),
('user_002', 'lisi', '李四', 'lisi@example.com', '13800138002', '女', '2001-08-22', '$2b$12$WlMqssL5zdDzfiOzUIiuW.x9LAE6TUTdtlEBoCwo2Mjxo0W3e8Bo.'),
('user_003', 'wangwu', '王五', 'wangwu@example.com', '13800138003', '男', '2003-01-10', '$2b$12$WlMqssL5zdDzfiOzUIiuW.x9LAE6TUTdtlEBoCwo2Mjxo0W3e8Bo.'),
('lixiaoming', 'lixiaoming', '李晓明', 'lixiaoming@example.com', '13900139001', '男', '2005-09-01', '$2b$12$WlMqssL5zdDzfiOzUIiuW.x9LAE6TUTdtlEBoCwo2Mjxo0W3e8Bo.'),
('zhangboshuai', 'zhangboshuai', '张博帅', 'zhangboshuai@example.com', '13900139002', '男', '2004-05-20', '$2b$12$WlMqssL5zdDzfiOzUIiuW.x9LAE6TUTdtlEBoCwo2Mjxo0W3e8Bo.'),
('liuyinghong', 'liuyinghong', '刘英红', 'liuyinghong@example.com', '13900139003', '女', '2003-11-11', '$2b$12$WlMqssL5zdDzfiOzUIiuW.x9LAE6TUTdtlEBoCwo2Mjxo0W3e8Bo.');

-- 插入学生详细信息
INSERT INTO student_profiles (user_id, student_id, grade_level, major, class_name, enrollment_year, current_semester) VALUES
('user_001', '2022001001', '大二', '计算机科学与技术', '计科2022-1班', 2022, 4),
('user_002', '2021002001', '大三', '数据科学与大数据技术', '数据2021-1班', 2021, 6),
('user_003', '2023003001', '大一', '人工智能', 'AI2023-1班', 2023, 2),
('lixiaoming', '2023004001', '大一', '水利工程', '水利2023-1班', 2023, 2),
('zhangboshuai', '2022005001', '大二', '计算机工程', '计工2022-2班', 2022, 4),
('liuyinghong', '2021006001', '大三', '数字传媒', '数媒2021-1班', 2021, 6);

-- 插入学习能力评估
INSERT INTO learning_assessments (user_id, subject, skill_level, assessment_score, assessment_date, assessment_type, strengths, weaknesses) VALUES
('user_001', 'Python编程', 'intermediate', 78.5, '2024-06-15', '综合评估', '逻辑思维清晰，代码结构良好', '算法优化能力需要提升'),
('user_001', '数据结构', 'beginner', 65.0, '2024-06-10', '期中考试', '基础概念掌握较好', '复杂数据结构理解不够深入'),
('user_002', '机器学习', 'advanced', 88.0, '2024-06-20', '项目评估', '理论基础扎实，实践能力强', '深度学习模型调优经验不足'),
('user_002', '统计学', 'intermediate', 82.5, '2024-06-18', '综合评估', '数学基础好，统计思维强', '实际应用场景理解需加强'),
('user_003', 'C++编程', 'beginner', 72.0, '2024-06-25', '期末考试', '学习态度认真，基础扎实', '面向对象编程概念需要加强'),
('lixiaoming', '高等数学', 'beginner', 68.0, '2024-06-22', '期末考试', '几何部分掌握较好', '微积分部分理解不深，应用题失分较多'),
('zhangboshuai', '操作系统', 'intermediate', 75.0, '2024-06-23', '期末考试', '对进程管理理解较好', '内存管理和文件系统部分薄弱'),
('liuyinghong', 'UI/UX设计', 'intermediate', 85.0, '2024-06-18', '项目作品', '色彩搭配和布局感强', '用户研究方法论需加强');

-- 插入学习记录
INSERT INTO learning_records (user_id, course_name, course_code, completion_rate, current_progress, study_hours, last_study_date, performance_score, difficulty_level) VALUES
('user_001', 'Python程序设计', 'CS101', 85.5, '第8章：面向对象编程', 45.5, '2024-07-08', 78.5, 'intermediate'),
('user_001', '数据结构与算法', 'CS201', 60.0, '第5章：树结构', 32.0, '2024-07-07', 65.0, 'intermediate'),
('user_002', '机器学习基础', 'AI301', 92.0, '第12章：深度学习入门', 68.5, '2024-07-09', 88.0, 'advanced'),
('user_002', '数据挖掘技术', 'DS302', 78.0, '第9章：聚类分析', 52.0, '2024-07-08', 82.5, 'intermediate'),
('user_003', 'C++程序设计基础', 'CS102', 70.0, '第6章：函数与递归', 28.5, '2024-07-09', 72.0, 'beginner'),
('lixiaoming', '大学物理', 'PHY101', 75.0, '第7章：电磁学', 35.0, '2024-07-05', 71.0, 'intermediate'),
('zhangboshuai', '计算机网络', 'CS202', 80.0, '第7章：应用层', 40.0, '2024-07-10', 82.0, 'intermediate'),
('liuyinghong', '视频剪辑与特效', 'DM301', 90.0, '项目实践：制作短片', 60.0, '2024-07-08', 88.0, 'intermediate');

-- 插入兴趣偏好
INSERT INTO user_interests (user_id, interest_category, interest_name, interest_level) VALUES
('user_001', '编程技术', 'Web开发', 4),
('user_001', '编程技术', '游戏开发', 3),
('user_001', '运动健身', '篮球', 4),
('user_002', '数据科学', '数据可视化', 5),
('user_002', '数据科学', '机器学习', 5),
('user_003', '编程技术', '算法竞赛', 4),
('lixiaoming', '工程技术', '无人机航拍', 4),
('lixiaoming', '影视娱乐', '科幻电影', 3),
('zhangboshuai', '编程技术', '后端开发', 5),
('zhangboshuai', '运动健身', '跑步', 3),
('liuyinghong', '艺术设计', '插画', 5),
('liuyinghong', '旅行摄影', '人文摄影', 4);

-- 插入学习风格偏好
INSERT INTO learning_preferences (user_id, learning_style, preferred_pace, preferred_time, interaction_style, feedback_preference) VALUES
('user_001', 'visual', 'normal', '晚上8-10点', 'casual', '及时反馈'),
('user_002', 'reading', 'fast', '早上6-8点', 'formal', '详细分析'),
('user_003', 'kinesthetic', 'slow', '下午2-4点', 'encouraging', '鼓励为主'),
('lixiaoming', 'kinesthetic', 'normal', '周末下午', 'casual', '鼓励为主'),
('zhangboshuai', 'reading', 'fast', '深夜', 'formal', '详细分析'),
('liuyinghong', 'visual', 'normal', '下午', 'encouraging', '及时反馈');

-- 插入个性特征
INSERT INTO personality_traits (user_id, trait_name, trait_value, confidence_level, source) VALUES
('user_001', '学习动机', '目标导向，希望通过编程技能找到好工作', 0.85, '问卷调查'),
('user_001', '性格特点', '外向活泼，喜欢团队合作，但有时缺乏耐心', 0.78, '行为分析'),
('user_002', '学习动机', '对数据科学充满热情，希望从事AI相关研究', 0.92, '问卷调查'),
('user_002', '性格特点', '内向细致，逻辑思维强，追求完美', 0.88, '行为分析'),
('user_003', '学习动机', '对编程有浓厚兴趣，但还在探索具体方向', 0.75, '问卷调查'),
('lixiaoming', '学习动机', '对专业领域充满好奇，但对基础编程感到畏难', 0.80, '问卷调查'),
('lixiaoming', '性格特点', '积极主动，乐于提问，但有时容易分心', 0.75, '行为分析'),
('zhangboshuai', '学习动机', '技术驱动，享受解决复杂问题的过程', 0.90, '行为分析'),
('zhangboshuai', '性格特点', '专注，有毅力，但有时不善于求助', 0.80, '问卷调查'),
('liuyinghong', '学习动机', '创意驱动，希望作品能影响他人', 0.88, '问卷调查'),
('liuyinghong', '性格特点', '富有想象力，善于沟通，但对技术细节有时缺乏耐心', 0.82, '行为分析');
