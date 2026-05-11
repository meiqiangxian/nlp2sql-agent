-- =========================================================
-- 教务系统数据库初始化脚本（MySQL 8.0+）
-- =========================================================

-- 1) 创建数据库
CREATE DATABASE IF NOT EXISTS edu_system
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_general_ci;

USE edu_system;

-- 可选：先关闭外键检查，便于重复执行时先删表
SET FOREIGN_KEY_CHECKS = 0;

-- 2) 删除旧表（按依赖顺序逆序删除）
DROP TABLE IF EXISTS class_schedule;
DROP TABLE IF EXISTS classrooms;
DROP TABLE IF EXISTS grades;
DROP TABLE IF EXISTS enrollments;
DROP TABLE IF EXISTS course_offerings;
DROP TABLE IF EXISTS courses;
DROP TABLE IF EXISTS students;
DROP TABLE IF EXISTS teachers;
DROP TABLE IF EXISTS classes;
DROP TABLE IF EXISTS majors;
DROP TABLE IF EXISTS departments;
DROP TABLE IF EXISTS terms;

SET FOREIGN_KEY_CHECKS = 1;

-- 3) 学期表
CREATE TABLE terms (
  term_id          BIGINT PRIMARY KEY AUTO_INCREMENT,
  term_code        VARCHAR(20) NOT NULL UNIQUE COMMENT '如 2025-FALL',
  term_name        VARCHAR(50) NOT NULL COMMENT '如 2025-2026学年第一学期',
  start_date       DATE NOT NULL,
  end_date         DATE NOT NULL,
  created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CHECK (end_date >= start_date)
) ENGINE=InnoDB COMMENT='学期信息';

-- 4) 院系
CREATE TABLE departments (
  department_id    BIGINT PRIMARY KEY AUTO_INCREMENT,
  dept_code        VARCHAR(20) NOT NULL UNIQUE COMMENT '院系编码',
  dept_name        VARCHAR(100) NOT NULL UNIQUE COMMENT '院系名称',
  dean_name        VARCHAR(50) NULL COMMENT '院长姓名',
  phone            VARCHAR(30) NULL,
  created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB COMMENT='院系表';

-- 5) 专业
CREATE TABLE majors (
  major_id          BIGINT PRIMARY KEY AUTO_INCREMENT,
  department_id     BIGINT NOT NULL,
  major_code        VARCHAR(20) NOT NULL UNIQUE COMMENT '专业编码',
  major_name        VARCHAR(100) NOT NULL COMMENT '专业名称',
  education_level   ENUM('专科','本科','硕士','博士') NOT NULL DEFAULT '本科',
  years_length      TINYINT NOT NULL DEFAULT 4 COMMENT '学制(年)',
  created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_majors_department
    FOREIGN KEY (department_id) REFERENCES departments(department_id)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB COMMENT='专业表';

-- 6) 班级
CREATE TABLE classes (
  class_id            BIGINT PRIMARY KEY AUTO_INCREMENT,
  major_id            BIGINT NOT NULL,
  class_code          VARCHAR(30) NOT NULL UNIQUE COMMENT '班级编码，如 CS2023-1',
  class_name          VARCHAR(100) NOT NULL COMMENT '班级名称',
  grade_year          SMALLINT NOT NULL COMMENT '年级，如 2023',
  counselor_name      VARCHAR(50) NULL COMMENT '辅导员',
  created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_classes_major
    FOREIGN KEY (major_id) REFERENCES majors(major_id)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB COMMENT='班级表';

-- 7) 教师
CREATE TABLE teachers (
  teacher_id          BIGINT PRIMARY KEY AUTO_INCREMENT,
  teacher_no          VARCHAR(30) NOT NULL UNIQUE COMMENT '工号',
  teacher_name        VARCHAR(50) NOT NULL,
  gender              ENUM('男','女','其他') DEFAULT '其他',
  title_level         ENUM('助教','讲师','副教授','教授') DEFAULT '讲师',
  department_id       BIGINT NOT NULL,
  email               VARCHAR(100) NULL UNIQUE,
  phone               VARCHAR(30) NULL,
  hire_date           DATE NULL,
  status              ENUM('在职','离职','返聘') NOT NULL DEFAULT '在职',
  created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_teachers_department
    FOREIGN KEY (department_id) REFERENCES departments(department_id)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB COMMENT='教师表';

-- 8) 学生
CREATE TABLE students (
  student_id          BIGINT PRIMARY KEY AUTO_INCREMENT,
  student_no          VARCHAR(30) NOT NULL UNIQUE COMMENT '学号',
  student_name        VARCHAR(50) NOT NULL,
  gender              ENUM('男','女','其他') DEFAULT '其他',
  class_id            BIGINT NOT NULL,
  major_id            BIGINT NOT NULL,
  department_id       BIGINT NOT NULL,
  enroll_year         SMALLINT NOT NULL,
  birth_date          DATE NULL,
  email               VARCHAR(100) NULL UNIQUE,
  phone               VARCHAR(30) NULL,
  status              ENUM('在读','休学','退学','毕业') NOT NULL DEFAULT '在读',
  created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_students_class
    FOREIGN KEY (class_id) REFERENCES classes(class_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_students_major
    FOREIGN KEY (major_id) REFERENCES majors(major_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_students_department
    FOREIGN KEY (department_id) REFERENCES departments(department_id)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB COMMENT='学生表';

-- 9) 课程
CREATE TABLE courses (
  course_id            BIGINT PRIMARY KEY AUTO_INCREMENT,
  course_code          VARCHAR(30) NOT NULL UNIQUE COMMENT '课程编码',
  course_name          VARCHAR(100) NOT NULL,
  credit               DECIMAL(3,1) NOT NULL DEFAULT 2.0,
  total_hours          SMALLINT NOT NULL DEFAULT 32,
  course_type          ENUM('必修','选修','实践','通识') NOT NULL DEFAULT '必修',
  department_id        BIGINT NOT NULL COMMENT '开课院系',
  created_at           DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at           DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_courses_department
    FOREIGN KEY (department_id) REFERENCES departments(department_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CHECK (credit > 0),
  CHECK (total_hours > 0)
) ENGINE=InnoDB COMMENT='课程表';

-- 10) 开课（某学期某课程由某教师开设）
CREATE TABLE course_offerings (
  offering_id            BIGINT PRIMARY KEY AUTO_INCREMENT,
  course_id              BIGINT NOT NULL,
  term_id                BIGINT NOT NULL,
  teacher_id             BIGINT NOT NULL,
  max_students           INT NOT NULL DEFAULT 60,
  selected_students      INT NOT NULL DEFAULT 0,
  assessment_method      VARCHAR(100) DEFAULT '平时+期末',
  created_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_offering_course
    FOREIGN KEY (course_id) REFERENCES courses(course_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_offering_term
    FOREIGN KEY (term_id) REFERENCES terms(term_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_offering_teacher
    FOREIGN KEY (teacher_id) REFERENCES teachers(teacher_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT uk_offering_unique
    UNIQUE (course_id, term_id, teacher_id),
  CHECK (max_students >= 1),
  CHECK (selected_students >= 0)
) ENGINE=InnoDB COMMENT='开课表';

-- 11) 选课
CREATE TABLE enrollments (
  enrollment_id          BIGINT PRIMARY KEY AUTO_INCREMENT,
  offering_id            BIGINT NOT NULL,
  student_id             BIGINT NOT NULL,
  enroll_time            DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  enroll_status          ENUM('已选','退选') NOT NULL DEFAULT '已选',
  created_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_enrollment_offering
    FOREIGN KEY (offering_id) REFERENCES course_offerings(offering_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_enrollment_student
    FOREIGN KEY (student_id) REFERENCES students(student_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT uk_enrollment_unique
    UNIQUE (offering_id, student_id)
) ENGINE=InnoDB COMMENT='选课记录';

-- 12) 成绩
CREATE TABLE grades (
  grade_id               BIGINT PRIMARY KEY AUTO_INCREMENT,
  enrollment_id          BIGINT NOT NULL UNIQUE,
  usual_score            DECIMAL(5,2) NULL,
  midterm_score          DECIMAL(5,2) NULL,
  final_score            DECIMAL(5,2) NULL,
  total_score            DECIMAL(5,2) NULL,
  gpa_point              DECIMAL(3,2) NULL COMMENT '绩点',
  pass_flag              TINYINT(1) GENERATED ALWAYS AS (CASE WHEN total_score >= 60 THEN 1 ELSE 0 END) STORED,
  remark                 VARCHAR(255) NULL,
  created_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_grades_enrollment
    FOREIGN KEY (enrollment_id) REFERENCES enrollments(enrollment_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CHECK (usual_score IS NULL OR (usual_score BETWEEN 0 AND 100)),
  CHECK (midterm_score IS NULL OR (midterm_score BETWEEN 0 AND 100)),
  CHECK (final_score IS NULL OR (final_score BETWEEN 0 AND 100)),
  CHECK (total_score IS NULL OR (total_score BETWEEN 0 AND 100)),
  CHECK (gpa_point IS NULL OR (gpa_point BETWEEN 0 AND 4.5))
) ENGINE=InnoDB COMMENT='成绩表';

-- 13) 教室
CREATE TABLE classrooms (
  classroom_id           BIGINT PRIMARY KEY AUTO_INCREMENT,
  building_name          VARCHAR(100) NOT NULL,
  room_no                VARCHAR(30) NOT NULL,
  capacity               INT NOT NULL DEFAULT 60,
  room_type              ENUM('普通教室','机房','实验室','多媒体教室') NOT NULL DEFAULT '普通教室',
  created_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT uk_classroom UNIQUE (building_name, room_no),
  CHECK (capacity > 0)
) ENGINE=InnoDB COMMENT='教室信息';

-- 14) 排课
CREATE TABLE class_schedule (
  schedule_id            BIGINT PRIMARY KEY AUTO_INCREMENT,
  offering_id            BIGINT NOT NULL,
  classroom_id           BIGINT NOT NULL,
  week_day               TINYINT NOT NULL COMMENT '1~7 对应周一到周日',
  section_start          TINYINT NOT NULL COMMENT '起始节次',
  section_end            TINYINT NOT NULL COMMENT '结束节次',
  week_start             TINYINT NOT NULL DEFAULT 1 COMMENT '起始教学周',
  week_end               TINYINT NOT NULL DEFAULT 16 COMMENT '结束教学周',
  created_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_schedule_offering
    FOREIGN KEY (offering_id) REFERENCES course_offerings(offering_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_schedule_classroom
    FOREIGN KEY (classroom_id) REFERENCES classrooms(classroom_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CHECK (week_day BETWEEN 1 AND 7),
  CHECK (section_start >= 1),
  CHECK (section_end >= section_start),
  CHECK (week_start >= 1),
  CHECK (week_end >= week_start)
) ENGINE=InnoDB COMMENT='课程排课';

-- =========================================================
-- 15) 初始化演示数据
-- =========================================================

INSERT INTO terms(term_code, term_name, start_date, end_date) VALUES
('2025-FALL', '2025-2026学年第一学期', '2025-09-01', '2026-01-15');

INSERT INTO departments(dept_code, dept_name, dean_name, phone) VALUES
('CS', '计算机学院', '张院长', '010-88880001'),
('MATH', '数学学院', '李院长', '010-88880002');

INSERT INTO majors(department_id, major_code, major_name, education_level, years_length) VALUES
(1, 'CS-SE', '软件工程', '本科', 4),
(1, 'CS-AI', '人工智能', '本科', 4),
(2, 'MATH-STAT', '统计学', '本科', 4);

INSERT INTO classes(major_id, class_code, class_name, grade_year, counselor_name) VALUES
(1, 'SE2023-1', '软件工程2023级1班', 2023, '王老师'),
(2, 'AI2023-1', '人工智能2023级1班', 2023, '赵老师');

INSERT INTO teachers(teacher_no, teacher_name, gender, title_level, department_id, email, phone, hire_date, status) VALUES
('T1001', '陈老师', '男', '副教授', 1, 'chen@edu.edu', '13800000001', '2018-09-01', '在职'),
('T1002', '刘老师', '女', '讲师',   1, 'liu@edu.edu',  '13800000002', '2020-03-01', '在职'),
('T2001', '吴老师', '男', '教授',   2, 'wu@edu.edu',   '13800000003', '2015-09-01', '在职');

INSERT INTO students(student_no, student_name, gender, class_id, major_id, department_id, enroll_year, birth_date, email, phone, status) VALUES
('20230001', '张三', '男', 1, 1, 1, 2023, '2005-01-12', 'zhangsan@stu.edu', '13900000001', '在读'),
('20230002', '李四', '女', 1, 1, 1, 2023, '2005-05-03', 'lisi@stu.edu',     '13900000002', '在读'),
('20230003', '王五', '男', 2, 2, 1, 2023, '2004-11-20', 'wangwu@stu.edu',   '13900000003', '在读');

INSERT INTO courses(course_code, course_name, credit, total_hours, course_type, department_id) VALUES
('CS101', '程序设计基础', 3.0, 48, '必修', 1),
('CS201', '数据库系统',   3.5, 56, '必修', 1),
('MATH101', '高等数学',   4.0, 64, '必修', 2);

INSERT INTO course_offerings(course_id, term_id, teacher_id, max_students, selected_students, assessment_method) VALUES
(1, 1, 1, 80, 3, '平时40%+期末60%'),
(2, 1, 2, 60, 2, '实验20%+平时20%+期末60%'),
(3, 1, 3, 120, 1, '平时30%+期末70%');

INSERT INTO enrollments(offering_id, student_id, enroll_status) VALUES
(1, 1, '已选'),
(1, 2, '已选'),
(1, 3, '已选'),
(2, 1, '已选'),
(2, 2, '已选'),
(3, 3, '已选');

INSERT INTO grades(enrollment_id, usual_score, midterm_score, final_score, total_score, gpa_point, remark) VALUES
(1, 88, 85, 90, 88.8, 3.8, '表现优秀'),
(2, 78, 80, 82, 80.6, 3.0, '良好'),
(3, 92, 90, 95, 92.9, 4.2, '非常优秀'),
(4, 85, 82, 88, 85.4, 3.6, NULL),
(5, 75, 70, 79, 75.6, 2.6, NULL),
(6, 80, 78, 84, 81.4, 3.2, NULL);

INSERT INTO classrooms(building_name, room_no, capacity, room_type) VALUES
('一教', '101', 80, '多媒体教室'),
('一教', '205', 60, '普通教室'),
('实训楼', '301', 40, '机房');

INSERT INTO class_schedule(offering_id, classroom_id, week_day, section_start, section_end, week_start, week_end) VALUES
(1, 1, 1, 1, 2, 1, 16),
(2, 3, 3, 3, 4, 1, 16),
(3, 2, 5, 1, 2, 1, 16);

-- =========================================================
-- 16) 常用查询示例
-- =========================================================

-- 查询某学生本学期已选课程
-- SELECT s.student_name, c.course_name, t.term_name, e.enroll_status
-- FROM enrollments e
-- JOIN students s ON s.student_id = e.student_id
-- JOIN course_offerings o ON o.offering_id = e.offering_id
-- JOIN courses c ON c.course_id = o.course_id
-- JOIN terms t ON t.term_id = o.term_id
-- WHERE s.student_no = '20230001';

-- 查询某课程成绩分布
-- SELECT c.course_name, g.total_score
-- FROM grades g
-- JOIN enrollments e ON e.enrollment_id = g.enrollment_id
-- JOIN course_offerings o ON o.offering_id = e.offering_id
-- JOIN courses c ON c.course_id = o.course_id
-- WHERE c.course_code = 'CS101';

-- 查询课程排课信息
-- SELECT c.course_name, cl.building_name, cl.room_no, cs.week_day, cs.section_start, cs.section_end
-- FROM class_schedule cs
-- JOIN course_offerings o ON o.offering_id = cs.offering_id
-- JOIN courses c ON c.course_id = o.course_id
-- JOIN classrooms cl ON cl.classroom_id = cs.classroom_id;
