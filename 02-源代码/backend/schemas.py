"""接口请求参数模型（Pydantic）。

用于 FastAPI 请求体自动校验、类型转换与接口文档生成。
所有字段约束与数据库表结构保持一致，减少无效请求进入业务层。
"""
from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    account: str = Field(min_length=1, max_length=30, description="管理员账号 / 教师工号 / 学号")
    password: str = Field(min_length=1, max_length=64, description="登录口令明文")


class ClassCreate(BaseModel):
    class_name: str = Field(min_length=1, max_length=50)
    major: str = Field(min_length=1, max_length=50)
    grade: int = Field(ge=2000, le=2100)
    advisor: Optional[str] = Field(default=None, max_length=20)


class ClassUpdate(ClassCreate):
    pass


class StudentCreate(BaseModel):
    student_id: str = Field(pattern=r"^[0-9]{11}$", description="11 位数字学号")
    s_name: str = Field(min_length=1, max_length=20)
    gender: Literal["男", "女"] = "男"
    birth_date: Optional[date] = None
    class_id: int = Field(ge=1)
    phone: Optional[str] = Field(default=None, max_length=20)
    s_status: Literal["在读", "休学", "退学", "毕业"] = "在读"
    password: Optional[str] = Field(default=None, max_length=64, description="不填则使用演示初始密码")


class StudentUpdate(BaseModel):
    s_name: str = Field(min_length=1, max_length=20)
    gender: Literal["男", "女"] = "男"
    birth_date: Optional[date] = None
    class_id: int = Field(ge=1)
    phone: Optional[str] = Field(default=None, max_length=20)
    s_status: Literal["在读", "休学", "退学", "毕业"] = "在读"


class TeacherCreate(BaseModel):
    teacher_id: str = Field(pattern=r"^T[0-9]{7}$", description="教师工号，如 T0000001")
    t_name: str = Field(min_length=1, max_length=20)
    title: Optional[Literal["助教", "讲师", "副教授", "教授"]] = None
    dept: Optional[str] = Field(default=None, max_length=50)
    password: Optional[str] = Field(default=None, max_length=64)


class TeacherUpdate(BaseModel):
    t_name: str = Field(min_length=1, max_length=20)
    title: Optional[Literal["助教", "讲师", "副教授", "教授"]] = None
    dept: Optional[str] = Field(default=None, max_length=50)


class CourseCreate(BaseModel):
    course_id: str = Field(pattern=r"^[A-Z]{2}[0-9]{4}$", description="课程编号：2 位大写字母 + 4 位数字")
    course_name: str = Field(min_length=1, max_length=50)
    credit: int = Field(ge=1, le=10)
    course_type: Literal["必修", "选修"] = "选修"
    hours: int = Field(default=0, ge=0, le=200)


class CourseUpdate(BaseModel):
    course_name: str = Field(min_length=1, max_length=50)
    credit: int = Field(ge=1, le=10)
    course_type: Literal["必修", "选修"] = "选修"
    hours: int = Field(default=0, ge=0, le=200)


class PrerequisiteCreate(BaseModel):
    course_id: str
    prereq_course_id: str


class OfferingCreate(BaseModel):
    course_id: str = Field(min_length=1, max_length=8)
    teacher_id: str = Field(min_length=1, max_length=8)
    term: str = Field(pattern=r"^20[0-9]{2}(春|秋)$")
    capacity: int = Field(ge=1, le=500)
    classroom: Optional[str] = Field(default=None, max_length=30)
    schedule: Optional[str] = Field(default=None, max_length=60)


class OfferingUpdate(BaseModel):
    course_id: str = Field(min_length=1, max_length=8)
    teacher_id: str = Field(min_length=1, max_length=8)
    term: str = Field(pattern=r"^20[0-9]{2}(春|秋)$")
    capacity: int = Field(ge=1, le=500)
    classroom: Optional[str] = Field(default=None, max_length=30)
    schedule: Optional[str] = Field(default=None, max_length=60)


class EnrollIn(BaseModel):
    offering_id: int = Field(ge=1)


class GradeIn(BaseModel):
    offering_id: int = Field(ge=1)
    student_id: str = Field(pattern=r"^[0-9]{11}$")
    grade: Optional[float] = Field(default=None, description="正常考试为 0~100；缺考/缓考请传 null")
    status: Literal["正常", "缺考", "缓考"] = "正常"