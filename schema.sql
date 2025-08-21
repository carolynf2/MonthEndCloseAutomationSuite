-- Chatbot Response Management System Database Schema

-- Create conversations table
CREATE TABLE conversations (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(255),
    query_text TEXT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create chatbot_responses table
CREATE TABLE chatbot_responses (
    id SERIAL PRIMARY KEY,
    conversation_id INT REFERENCES conversations(id),
    proposed_answer TEXT NOT NULL,
    confidence_score DECIMAL(3,2) NOT NULL,
    is_admin_reviewed BOOLEAN DEFAULT FALSE,
    admin_id VARCHAR(255),
    fixed_answer TEXT,
    review_timestamp TIMESTAMP,
    final_answer TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create admin_users table for authentication
CREATE TABLE admin_users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(255) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for better performance
CREATE INDEX idx_conversations_user_id ON conversations(user_id);
CREATE INDEX idx_conversations_timestamp ON conversations(timestamp);
CREATE INDEX idx_responses_conversation_id ON chatbot_responses(conversation_id);
CREATE INDEX idx_responses_confidence_score ON chatbot_responses(confidence_score);
CREATE INDEX idx_responses_admin_reviewed ON chatbot_responses(is_admin_reviewed);