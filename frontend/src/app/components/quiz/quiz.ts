import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';

import { ApiService } from '../../services/api.service';
import { StudentService } from '../../services/student.service';
import { QuizResponse, EvaluateResponse, QuizQuestion } from '../../models/api.models';

type Phase = 'setup' | 'quiz' | 'results';

interface QuizConfig {
  topic: string;
  difficulty: string;
  numQuestions: number;
  language: string;
  autoDifficulty: boolean;
}

@Component({
  selector: 'app-quiz',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './quiz.html',
  styleUrls: ['./quiz.scss'],
})
export class QuizComponent implements OnInit {
  phase: Phase = 'setup';
  quiz: QuizResponse | null = null;
  evalResult: EvaluateResponse | null = null;

  isGenerating = false;
  isEvaluating = false;
  errorMsg = '';

  currentIndex = 0;
  selectedAnswers: string[] = [];

  config: QuizConfig = {
    topic: '',
    difficulty: 'medium',
    numQuestions: 5,
    language: 'English',
    autoDifficulty: true,
  };

  difficulties = [
    { value: 'easy',   label: 'Easy',   icon: '🟢' },
    { value: 'medium', label: 'Medium', icon: '🟡' },
    { value: 'hard',   label: 'Hard',   icon: '🔴' },
  ];

  languages = ['English', 'Hindi', 'Tamil', 'Bengali', 'Telugu', 'Marathi'];

  quickTopics = [
    'Photosynthesis', 'Newton\'s Laws', 'French Revolution',
    'Quadratic Equations', 'Indian Constitution', 'Python Basics',
    'Acids and Bases', 'Coordinate Geometry',
  ];

  constructor(
    private api: ApiService,
    private studentSvc: StudentService,
    private router: Router,
  ) {}

  ngOnInit(): void {
    this.config.language = this.studentSvc.state.language;
  }

  generateQuiz(): void {
    if (!this.config.topic.trim()) return;
    this.isGenerating = true;
    this.errorMsg = '';

    this.api.generateQuiz({
      topic: this.config.topic,
      difficulty: this.config.difficulty,
      num_questions: this.config.numQuestions,
      language: this.config.language,
      student_id: this.studentSvc.state.studentId,
      auto_difficulty: this.config.autoDifficulty,
    }).subscribe({
      next: quiz => {
        this.quiz = quiz;
        this.selectedAnswers = new Array(quiz.questions.length).fill('');
        this.currentIndex = 0;
        this.phase = 'quiz';
        this.isGenerating = false;
      },
      error: err => {
        this.isGenerating = false;
        this.errorMsg = err.message;
      },
    });
  }

  selectAnswer(letter: string): void {
    this.selectedAnswers[this.currentIndex] = letter;
  }

  nextQuestion(): void {
    if (this.currentIndex < (this.quiz?.questions.length ?? 0) - 1) {
      this.currentIndex++;
    }
  }

  prevQuestion(): void {
    if (this.currentIndex > 0) this.currentIndex--;
  }

  submitQuiz(): void {
    if (!this.quiz || !this.allAnswered) return;
    this.isEvaluating = true;

    this.api.evaluateAnswers({
      quiz: this.quiz.questions,
      user_answers: this.selectedAnswers,
      topic: this.quiz.topic,
      student_id: this.studentSvc.state.studentId,
      language: this.config.language,
    }).subscribe({
      next: result => {
        this.evalResult = result;
        this.phase = 'results';
        this.isEvaluating = false;
      },
      error: err => {
        this.isEvaluating = false;
        this.errorMsg = err.message;
      },
    });
  }

  retakeQuiz(): void {
    this.selectedAnswers = new Array(this.quiz?.questions.length ?? 0).fill('');
    this.currentIndex = 0;
    this.phase = 'quiz';
  }

  newQuiz(): void {
    this.quiz = null;
    this.evalResult = null;
    this.phase = 'setup';
    this.config.topic = '';
  }

  goToProgress(): void {
    this.router.navigate(['/progress']);
  }

  askAboutNextTopic(): void {
    if (this.evalResult?.next_topic_suggestion) {
      this.studentSvc.update({ currentTopic: this.evalResult.next_topic_suggestion });
      this.router.navigate(['/chat'], {
        queryParams: { q: `Explain ${this.evalResult.next_topic_suggestion} to me` }
      });
    }
  }

  get currentQuestion(): QuizQuestion {
    return this.quiz!.questions[this.currentIndex];
  }

  get progressPct(): number {
    if (!this.quiz) return 0;
    return ((this.currentIndex + 1) / this.quiz.questions.length) * 100;
  }

  get allAnswered(): boolean {
    return this.selectedAnswers.every(a => !!a);
  }

  get scoreArc(): number {
    // Circumference of r=42 circle = 2π×42 ≈ 264
    return ((this.evalResult?.score ?? 0) / 100) * 264;
  }

  optionLetter(index: number): string {
    return ['A', 'B', 'C', 'D'][index] ?? 'A';
  }
}
