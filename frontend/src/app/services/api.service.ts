import { Injectable } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Observable, throwError } from 'rxjs';
import { catchError, retry } from 'rxjs/operators';
import { environment } from '../../environments/environment';
import {
  ChatRequest, ChatResponse,
  QuizRequest, QuizResponse,
  EvaluateRequest, EvaluateResponse,
  ProgressResponse, TranscriptionResponse,
} from '../models/api.models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private base = environment.apiUrl;

  constructor(private http: HttpClient) {}

  // ── Chat ──────────────────────────────────────────────────────────────────
  sendMessage(req: ChatRequest): Observable<ChatResponse> {
    return this.http.post<ChatResponse>(`${this.base}/chat/`, req).pipe(
      retry(1),
      catchError(this.handleError)
    );
  }

  // ── Quiz ──────────────────────────────────────────────────────────────────
  generateQuiz(req: QuizRequest): Observable<QuizResponse> {
    return this.http.post<QuizResponse>(`${this.base}/quiz/generate`, req).pipe(
      catchError(this.handleError)
    );
  }

  // ── Evaluate ──────────────────────────────────────────────────────────────
  evaluateAnswers(req: EvaluateRequest): Observable<EvaluateResponse> {
    return this.http.post<EvaluateResponse>(`${this.base}/evaluate/`, req).pipe(
      catchError(this.handleError)
    );
  }

  // ── Progress ──────────────────────────────────────────────────────────────
  getProgress(studentId: string): Observable<ProgressResponse> {
    return this.http.get<ProgressResponse>(`${this.base}/progress/${studentId}`).pipe(
      catchError(this.handleError)
    );
  }

  resetProgress(studentId: string): Observable<any> {
    return this.http.delete(`${this.base}/progress/${studentId}/reset`).pipe(
      catchError(this.handleError)
    );
  }

  // ── Speech ────────────────────────────────────────────────────────────────
  transcribeAudio(audioBlob: Blob, language = 'auto'): Observable<TranscriptionResponse> {
    const form = new FormData();
    form.append('audio', audioBlob, 'recording.wav');
    return this.http.post<TranscriptionResponse>(
      `${this.base}/speech/transcribe?language=${language}`, form
    ).pipe(catchError(this.handleError));
  }

  synthesizeSpeech(text: string, language = 'en'): Observable<Blob> {
    return this.http.post(
      `${this.base}/speech/synthesize`,
      { text, language },
      { responseType: 'blob' }
    ).pipe(catchError(this.handleError));
  }

  checkHealth(): Observable<any> {
    return this.http.get(`${this.base}/health`).pipe(catchError(this.handleError));
  }

  private handleError(error: HttpErrorResponse): Observable<never> {
    let message = 'An unexpected error occurred. Please try again.';
    if (error.status === 0) {
      message = 'Cannot connect to AI Guru server. Make sure the backend is running on port 8000.';
    } else if (error.status === 503) {
      message = 'AI model is loading. Please wait a moment and retry.';
    } else if (error.error?.detail) {
      message = error.error.detail;
    }
    return throwError(() => new Error(message));
  }
}
