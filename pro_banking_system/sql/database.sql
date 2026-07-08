
CREATE DATABASE pro_banking_system;
USE pro_banking_system;

CREATE TABLE users(
    id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100),
    email VARCHAR(100),
    phone VARCHAR(20),
    password VARCHAR(100),
    balance DECIMAL(12,2)
);

CREATE TABLE transactions(
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT,
    type VARCHAR(30),
    amount DECIMAL(12,2),
    date DATETIME
);

CREATE TABLE loans(
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT,
    amount DECIMAL(12,2),
    status VARCHAR(50)
);

CREATE TABLE otp_verifications(
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT,
    phone VARCHAR(20),
    otp VARCHAR(10),
    expires_at DATETIME,
    verified TINYINT DEFAULT 0,
    created_at DATETIME
);
