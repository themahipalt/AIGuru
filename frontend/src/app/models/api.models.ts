/** Shared TypeScript models matching FastAPI response schemas */

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  sources?: { source: string; score: number }[];
  confidence?: number;
  fallbackUsed?: boolean;
}

export interface ChatRequest {
  message: string;
  student_id: string;
  language: string;
  subject?: string;
  conversation_history: { role: string; content: string }[];
}

export interface ChatResponse {
  response: string;
  sources: { source: string; score: number }[];
  confidence: number;
  subject_detected: string;
  language: string;
  fallback_used: boolean;
  student_id: string;
}

export interface QuizQuestion {
  id: number;
  question: string;
  options: string[];
  correct_answer: string;
  explanation: string;
}

export interface QuizResponse {
  topic: string;
  difficulty: string;
  language: string;
  questions: QuizQuestion[];
  total_questions: number;
  auto_adjusted: boolean;
}

export interface QuizRequest {
  topic: string;
  difficulty: string;
  num_questions: number;
  language: string;
  student_id: string;
  auto_difficulty: boolean;
}

export interface EvaluateRequest {
  quiz: QuizQuestion[];
  user_answers: string[];
  topic: string;
  student_id: string;
  language: string;
}

export interface QuestionFeedback {
  question_id: number;
  question: string;
  user_answer: string;
  correct_answer: string;
  is_correct: boolean;
  explanation: string;
}

export interface EvaluateResponse {
  score: number;
  correct: number;
  total: number;
  grade: string;
  overall_feedback: string;
  improvement_tips: string[];
  strong_areas: string[];
  weak_areas: string[];
  question_feedback: QuestionFeedback[];
  next_topic_suggestion: string;
}

export interface TopicProgress {
  attempts: number;
  correct: number;
  last_score: number;
  mastery: number;
  last_studied: string;
}

export interface ProgressResponse {
  student_id: string;
  overall_accuracy: number;
  total_questions_answered: number;
  session_count: number;
  weak_areas: string[];
  topics: Record<string, TopicProgress>;
}

export interface TranscriptionResponse {
  text: string;
  language: string;
  confidence: number;
}

export type AppLanguage = 'English' | 'Hindi' | 'Tamil' | 'Bengali' | 'Telugu' | 'Marathi';
export type QuizDifficulty = 'easy' | 'medium' | 'hard';
