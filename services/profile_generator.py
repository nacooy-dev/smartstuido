import logging
from datetime import datetime
from typing import Any, Dict, Optional

import mysql.connector
from fastapi import HTTPException

logger = logging.getLogger(__name__)

class UserProfileGenerator:
    """用户画像生成器"""
    
    def get_user_profile(self, db_conn: mysql.connector.connection.MySQLConnection, user_id: str) -> Dict[str, Any]:
        """获取完整的用户画像信息"""
        try:
            cursor = db_conn.cursor(dictionary=True)
            
            # 1. 一次性获取所有 "一" 端的数据 (users, student_profiles, learning_preferences)
            main_data_query = """
            SELECT 
                u.id, u.username, u.real_name, u.email, u.phone, u.gender, u.birth_date,
                sp.student_id, sp.grade_level, sp.major, sp.class_name, sp.enrollment_year, sp.current_semester, sp.academic_status,
                lp.learning_style, lp.preferred_pace, lp.preferred_time, lp.interaction_style, lp.feedback_preference
            FROM users u
            LEFT JOIN student_profiles sp ON u.id = sp.user_id
            LEFT JOIN learning_preferences lp ON u.id = lp.user_id
            WHERE u.id = %s
            """
            cursor.execute(main_data_query, (user_id,))
            main_data = cursor.fetchone()

            if not main_data:
                return {"error": "用户不存在"}

            # 分离数据
            basic_info_keys = ['id', 'username', 'real_name', 'email', 'phone', 'gender', 'birth_date']
            student_info_keys = ['student_id', 'grade_level', 'major', 'class_name', 'enrollment_year', 'current_semester', 'academic_status']
            preferences_keys = ['learning_style', 'preferred_pace', 'preferred_time', 'interaction_style', 'feedback_preference']

            basic_info = {k: main_data[k] for k in basic_info_keys if k in main_data}
            student_info = {k: main_data[k] for k in student_info_keys if main_data.get(k) is not None}
            preferences = {k: main_data[k] for k in preferences_keys if main_data.get(k) is not None}
            
            # 2. 分别获取所有 "多" 端的数据
            assessments = self._get_related_data(cursor, "learning_assessments", user_id, "assessment_date DESC")
            learning_records = self._get_related_data(cursor, "learning_records", user_id, "last_study_date DESC")
            interests = self._get_related_data(cursor, "user_interests", user_id, "interest_level DESC")
            personality = self._get_related_data(cursor, "personality_traits", user_id, "confidence_level DESC")
            
            # 生成格式化的用户画像描述
            profile_description = self._generate_profile_description({
                'basic_info': basic_info,
                'student_info': student_info,
                'assessments': assessments,
                'learning_records': learning_records,
                'interests': interests,
                'preferences': preferences,
                'personality': personality
            })
            
            return {
                "user_id": user_id,
                "user_profile_description": profile_description,
                "raw_data": {
                    "basic_info": basic_info or {},
                    "student_info": student_info or {},
                    "assessments": assessments,
                    "learning_records": learning_records,
                    "interests": interests,
                    "preferences": preferences or {},
                    "personality": personality
                }
            }
            
        except mysql.connector.Error as e:
            logger.error(f"查询用户画像失败: {e}")
            raise HTTPException(status_code=500, detail="查询用户画像失败")
    
    def _get_related_data(self, cursor, table_name: str, user_id: str, order_by: Optional[str] = None):
        """通用函数，用于从关联表中获取数据"""
        query = f"SELECT * FROM {table_name} WHERE user_id = %s"
        if order_by:
            query += f" ORDER BY {order_by}"
        
        cursor.execute(query, (user_id,))
        return cursor.fetchall()

    def _generate_profile_description(self, data: Dict[str, Any]) -> str:
        """生成格式化的用户画像描述"""
        basic_info = data.get('basic_info', {})
        student_info = data.get('student_info', {})
        assessments = data.get('assessments', [])
        learning_records = data.get('learning_records', [])
        interests = data.get('interests', [])
        preferences = data.get('preferences', {})
        personality = data.get('personality', [])

        # 构建用户画像描述
        description_parts = []

        # 基本信息部分
        if basic_info:
            name = basic_info.get('real_name', '该用户')
            gender = basic_info.get('gender', '')
            age = self._calculate_age(basic_info.get('birth_date')) if basic_info.get('birth_date') else None

            basic_desc = f"用户姓名：{name}"
            if gender:
                basic_desc += f"，性别：{gender}"
            if age:
                basic_desc += f"，年龄：{age}岁"
            description_parts.append(basic_desc + "。")

        # 学生信息部分
        if student_info:
            student_desc = f"学生信息：{student_info.get('grade_level', '')}学生"
            if student_info.get('major'):
                student_desc += f"，专业为{student_info.get('major')}"
            if student_info.get('class_name'):
                student_desc += f"，就读于{student_info.get('class_name')}"
            description_parts.append(student_desc + "。")

        # 学习能力评估部分
        if assessments:
            assessment_desc = "学习能力评估："
            strong_subjects = []
            weak_subjects = []

            for assessment in assessments[:3]:  # 取最近3个评估
                subject = assessment.get('subject', '')
                level = assessment.get('skill_level', '')
                score = assessment.get('assessment_score', 0)

                if score >= 80:
                    strong_subjects.append(f"{subject}({level})")
                elif score < 70:
                    weak_subjects.append(f"{subject}({level})")

            if strong_subjects:
                assessment_desc += f"擅长{', '.join(strong_subjects)}"
            if weak_subjects:
                if strong_subjects:
                    assessment_desc += f"，需要加强{', '.join(weak_subjects)}"
                else:
                    assessment_desc += f"需要加强{', '.join(weak_subjects)}"

            description_parts.append(assessment_desc + "。")

        # 学习记录部分
        if learning_records:
            current_courses = []
            for record in learning_records[:3]:  # 取最近3门课程
                course_name = record.get('course_name', '')
                completion_rate = record.get('completion_rate', 0)
                progress = record.get('current_progress', '')

                if completion_rate > 0:
                    current_courses.append(f"{course_name}(完成度{completion_rate}%)")

            if current_courses:
                learning_desc = f"当前学习课程：{', '.join(current_courses)}"
                description_parts.append(learning_desc + "。")

        # 兴趣偏好部分
        if interests:
            high_interests = [interest.get('interest_name', '')
                            for interest in interests
                            if interest.get('interest_level', 0) >= 4][:5]

            if high_interests:
                interest_desc = f"兴趣爱好：对{', '.join(high_interests)}特别感兴趣"
                description_parts.append(interest_desc + "。")

        # 学习偏好部分
        if preferences:
            pref_desc = "学习偏好："
            learning_style = preferences.get('learning_style', '')
            preferred_pace = preferences.get('preferred_pace', '')
            interaction_style = preferences.get('interaction_style', '')

            style_map = {'visual': '视觉学习者', 'auditory': '听觉学习者', 'kinesthetic': '动手实践者', 'reading': '阅读学习者'}
            pace_map = {'slow': '喜欢慢节奏学习', 'normal': '适应正常节奏', 'fast': '喜欢快节奏学习'}
            interaction_map = {'formal': '偏好正式的交流方式', 'casual': '喜欢轻松的交流氛围', 'encouraging': '需要鼓励和支持'}

            pref_parts = []
            if learning_style in style_map: pref_parts.append(style_map[learning_style])
            if preferred_pace in pace_map: pref_parts.append(pace_map[preferred_pace])
            if interaction_style in interaction_map: pref_parts.append(interaction_map[interaction_style])

            if pref_parts:
                pref_desc += '，'.join(pref_parts)
                description_parts.append(pref_desc + "。")

        # 个性特征部分
        if personality:
            personality_desc = "个性特征："
            traits = [f"{trait.get('trait_name', '')}方面{trait.get('trait_value', '')}" for trait in personality[:3] if trait.get('trait_name') and trait.get('trait_value')]
            if traits:
                personality_desc += '；'.join(traits)
                description_parts.append(personality_desc + "。")

        # 组合所有描述
        full_description = '\n'.join(description_parts)

        # 添加指导建议
        guidance = self._generate_guidance_suggestions(data)
        if guidance:
            full_description += f"\n\n教学建议：{guidance}"

        return full_description

    def _calculate_age(self, birth_date) -> Optional[int]:
        """计算年龄"""
        if not birth_date: return None
        try:
            today = datetime.now().date()
            return today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
        except:
            return None

    def _generate_guidance_suggestions(self, data: Dict[str, Any]) -> str:
        """生成教学指导建议"""
        suggestions = []
        preferences = data.get('preferences', {})
        if preferences:
            learning_style = preferences.get('learning_style', '')
            if learning_style == 'visual': suggestions.append("多使用图表、图像和视觉化工具进行教学")
            elif learning_style == 'auditory': suggestions.append("可以通过讲解、讨论和音频材料进行教学")
            elif learning_style == 'kinesthetic': suggestions.append("安排更多实践操作和动手练习")
            elif learning_style == 'reading': suggestions.append("提供详细的文字资料和阅读材料")

        assessments = data.get('assessments', [])
        if assessments:
            weak_areas = [a.get('subject') for a in assessments if a.get('assessment_score', 0) < 70]
            if weak_areas: suggestions.append(f"重点关注{', '.join(weak_areas[:2])}等薄弱环节")

        personality = data.get('personality', [])
        for trait in personality:
            if '自信心不足' in trait.get('trait_value', ''): suggestions.append("多给予鼓励和正面反馈，建立学习自信心")
            elif '追求完美' in trait.get('trait_value', ''): suggestions.append("引导其接受渐进式学习，避免完美主义压力")

        return '；'.join(suggestions[:3]) if suggestions else ""

# Create a single, shared instance of the generator.
# Other modules can import this instance directly.
profile_generator = UserProfileGenerator()