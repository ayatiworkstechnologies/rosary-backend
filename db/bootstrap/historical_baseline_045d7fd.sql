
CREATE TABLE exams (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(150) NOT NULL, 
	academic_year VARCHAR(20) NOT NULL, 
	start_date DATE, 
	end_date DATE, 
	is_active BOOL NOT NULL, 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id)
)

;
CREATE INDEX ix_exams_id ON exams (id);

CREATE TABLE school_classes (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(50) NOT NULL, 
	section VARCHAR(20) NOT NULL, 
	academic_year VARCHAR(20) NOT NULL, 
	is_active BOOL NOT NULL, 
	PRIMARY KEY (id)
)

;
CREATE INDEX ix_school_classes_id ON school_classes (id);

CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(150) NOT NULL, 
	username VARCHAR(100) NOT NULL, 
	email VARCHAR(150), 
	password_hash VARCHAR(255) NOT NULL, 
	`role` VARCHAR(30) NOT NULL, 
	is_active BOOL, 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id)
)

;
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE INDEX ix_users_id ON users (id);
CREATE UNIQUE INDEX ix_users_username ON users (username);

CREATE TABLE circulars (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	title VARCHAR(250) NOT NULL, 
	category VARCHAR(100) NOT NULL, 
	description TEXT, 
	published_date DATE NOT NULL, 
	audience VARCHAR(30) NOT NULL, 
	class_id INTEGER, 
	attachment_url VARCHAR(500), 
	created_by INTEGER, 
	is_active BOOL NOT NULL, 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	FOREIGN KEY(class_id) REFERENCES school_classes (id) ON DELETE CASCADE, 
	FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE SET NULL
)

;
CREATE INDEX ix_circulars_audience ON circulars (audience);
CREATE INDEX ix_circulars_class_id ON circulars (class_id);
CREATE INDEX ix_circulars_id ON circulars (id);
CREATE INDEX ix_circulars_published_date ON circulars (published_date);

CREATE TABLE download_forms (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	title VARCHAR(200) NOT NULL, 
	category VARCHAR(100) NOT NULL, 
	description TEXT, 
	audience VARCHAR(30) NOT NULL, 
	class_id INTEGER, 
	file_name VARCHAR(255) NOT NULL, 
	file_url VARCHAR(500) NOT NULL, 
	published_date DATE NOT NULL, 
	is_active BOOL NOT NULL, 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	FOREIGN KEY(class_id) REFERENCES school_classes (id) ON DELETE CASCADE
)

;
CREATE INDEX ix_download_forms_audience ON download_forms (audience);
CREATE INDEX ix_download_forms_category ON download_forms (category);
CREATE INDEX ix_download_forms_class_id ON download_forms (class_id);
CREATE INDEX ix_download_forms_id ON download_forms (id);
CREATE INDEX ix_download_forms_published_date ON download_forms (published_date);

CREATE TABLE exam_schedules (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	exam_id INTEGER NOT NULL, 
	class_id INTEGER NOT NULL, 
	subject VARCHAR(100) NOT NULL, 
	exam_date DATE NOT NULL, 
	start_time TIME NOT NULL, 
	end_time TIME NOT NULL, 
	room VARCHAR(100), 
	instructions VARCHAR(500), 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_exam_class_subject_date UNIQUE (exam_id, class_id, subject, exam_date), 
	FOREIGN KEY(exam_id) REFERENCES exams (id) ON DELETE CASCADE, 
	FOREIGN KEY(class_id) REFERENCES school_classes (id) ON DELETE CASCADE
)

;
CREATE INDEX ix_exam_schedules_class_id ON exam_schedules (class_id);
CREATE INDEX ix_exam_schedules_exam_date ON exam_schedules (exam_date);
CREATE INDEX ix_exam_schedules_exam_id ON exam_schedules (exam_id);
CREATE INDEX ix_exam_schedules_id ON exam_schedules (id);

CREATE TABLE homework (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	class_id INTEGER NOT NULL, 
	teacher_user_id INTEGER NOT NULL, 
	subject VARCHAR(100) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	description TEXT, 
	assigned_date DATE NOT NULL, 
	due_date DATE NOT NULL, 
	attachment_url VARCHAR(500), 
	is_active BOOL NOT NULL, 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	FOREIGN KEY(class_id) REFERENCES school_classes (id) ON DELETE CASCADE, 
	FOREIGN KEY(teacher_user_id) REFERENCES users (id) ON DELETE CASCADE
)

;
CREATE INDEX ix_homework_class_id ON homework (class_id);
CREATE INDEX ix_homework_id ON homework (id);
CREATE INDEX ix_homework_teacher_user_id ON homework (teacher_user_id);

CREATE TABLE parent_profiles (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	phone VARCHAR(30), 
	alternate_phone VARCHAR(30), 
	occupation VARCHAR(150), 
	address TEXT, 
	city VARCHAR(100), 
	state VARCHAR(100), 
	pincode VARCHAR(20), 
	profile_image_url VARCHAR(500), 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
)

;
CREATE INDEX ix_parent_profiles_id ON parent_profiles (id);
CREATE UNIQUE INDEX ix_parent_profiles_user_id ON parent_profiles (user_id);

CREATE TABLE school_events (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	title VARCHAR(250) NOT NULL, 
	event_type VARCHAR(50) NOT NULL, 
	description TEXT, 
	start_date DATE NOT NULL, 
	end_date DATE, 
	start_time TIME, 
	end_time TIME, 
	location VARCHAR(200), 
	audience VARCHAR(30) NOT NULL, 
	class_id INTEGER, 
	created_by INTEGER, 
	is_active BOOL NOT NULL, 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	FOREIGN KEY(class_id) REFERENCES school_classes (id) ON DELETE CASCADE, 
	FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE SET NULL
)

;
CREATE INDEX ix_school_events_audience ON school_events (audience);
CREATE INDEX ix_school_events_class_id ON school_events (class_id);
CREATE INDEX ix_school_events_event_type ON school_events (event_type);
CREATE INDEX ix_school_events_id ON school_events (id);
CREATE INDEX ix_school_events_start_date ON school_events (start_date);

CREATE TABLE students (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	admission_no VARCHAR(50) NOT NULL, 
	roll_no VARCHAR(20), 
	full_name VARCHAR(150) NOT NULL, 
	date_of_birth DATE, 
	gender VARCHAR(20), 
	class_id INTEGER, 
	is_active BOOL NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(class_id) REFERENCES school_classes (id) ON DELETE SET NULL
)

;
CREATE UNIQUE INDEX ix_students_admission_no ON students (admission_no);
CREATE INDEX ix_students_class_id ON students (class_id);
CREATE INDEX ix_students_id ON students (id);

CREATE TABLE teacher_classes (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	teacher_user_id INTEGER NOT NULL, 
	class_id INTEGER NOT NULL, 
	subject VARCHAR(100), 
	is_class_teacher BOOL NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_teacher_class_subject UNIQUE (teacher_user_id, class_id, subject), 
	FOREIGN KEY(teacher_user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(class_id) REFERENCES school_classes (id) ON DELETE CASCADE
)

;
CREATE INDEX ix_teacher_classes_class_id ON teacher_classes (class_id);
CREATE INDEX ix_teacher_classes_id ON teacher_classes (id);
CREATE INDEX ix_teacher_classes_teacher_user_id ON teacher_classes (teacher_user_id);

CREATE TABLE teacher_profiles (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	employee_id VARCHAR(50) NOT NULL, 
	date_of_birth DATE, 
	gender VARCHAR(20), 
	phone VARCHAR(30), 
	designation VARCHAR(100), 
	department VARCHAR(100), 
	qualification VARCHAR(200), 
	specialization VARCHAR(150), 
	experience_years INTEGER, 
	joining_date DATE, 
	profile_image_url VARCHAR(500), 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
)

;
CREATE UNIQUE INDEX ix_teacher_profiles_employee_id ON teacher_profiles (employee_id);
CREATE INDEX ix_teacher_profiles_id ON teacher_profiles (id);
CREATE UNIQUE INDEX ix_teacher_profiles_user_id ON teacher_profiles (user_id);

CREATE TABLE attendance (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	student_id INTEGER NOT NULL, 
	class_id INTEGER NOT NULL, 
	attendance_date DATE NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	remarks TEXT, 
	marked_by INTEGER, 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_student_attendance_date UNIQUE (student_id, attendance_date), 
	FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE CASCADE, 
	FOREIGN KEY(class_id) REFERENCES school_classes (id) ON DELETE CASCADE, 
	FOREIGN KEY(marked_by) REFERENCES users (id) ON DELETE SET NULL
)

;
CREATE INDEX ix_attendance_attendance_date ON attendance (attendance_date);
CREATE INDEX ix_attendance_class_id ON attendance (class_id);
CREATE INDEX ix_attendance_id ON attendance (id);
CREATE INDEX ix_attendance_student_id ON attendance (student_id);

CREATE TABLE parent_students (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	parent_user_id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	relationship VARCHAR(50), 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_parent_student UNIQUE (parent_user_id, student_id), 
	FOREIGN KEY(parent_user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE CASCADE
)

;
CREATE INDEX ix_parent_students_id ON parent_students (id);
CREATE INDEX ix_parent_students_parent_user_id ON parent_students (parent_user_id);
CREATE INDEX ix_parent_students_student_id ON parent_students (student_id);

CREATE TABLE student_fees (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	student_id INTEGER NOT NULL, 
	academic_year VARCHAR(20) NOT NULL, 
	fee_title VARCHAR(150) NOT NULL, 
	fee_type VARCHAR(50) NOT NULL, 
	amount NUMERIC(10, 2) NOT NULL, 
	paid_amount NUMERIC(10, 2) NOT NULL, 
	due_date DATE NOT NULL, 
	paid_date DATE, 
	receipt_no VARCHAR(100), 
	payment_mode VARCHAR(50), 
	remarks TEXT, 
	is_active BOOL NOT NULL, 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE CASCADE
)

;
CREATE INDEX ix_student_fees_academic_year ON student_fees (academic_year);
CREATE INDEX ix_student_fees_due_date ON student_fees (due_date);
CREATE INDEX ix_student_fees_id ON student_fees (id);
CREATE INDEX ix_student_fees_student_id ON student_fees (student_id);

CREATE TABLE student_results (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	student_id INTEGER NOT NULL, 
	class_id INTEGER NOT NULL, 
	exam_id INTEGER NOT NULL, 
	teacher_user_id INTEGER, 
	subject VARCHAR(100) NOT NULL, 
	max_marks NUMERIC(6, 2) NOT NULL, 
	obtained_marks NUMERIC(6, 2), 
	result_status VARCHAR(20) NOT NULL DEFAULT 'PRESENT', 
	grade VARCHAR(10), 
	remarks TEXT, 
	created_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_student_exam_subject UNIQUE (student_id, exam_id, subject), 
	FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE CASCADE, 
	FOREIGN KEY(class_id) REFERENCES school_classes (id) ON DELETE CASCADE, 
	FOREIGN KEY(exam_id) REFERENCES exams (id) ON DELETE CASCADE, 
	FOREIGN KEY(teacher_user_id) REFERENCES users (id) ON DELETE SET NULL
)

;
CREATE INDEX ix_student_results_class_id ON student_results (class_id);
CREATE INDEX ix_student_results_exam_id ON student_results (exam_id);
CREATE INDEX ix_student_results_id ON student_results (id);
CREATE INDEX ix_student_results_student_id ON student_results (student_id);

