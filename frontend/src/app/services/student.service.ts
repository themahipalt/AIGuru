import { Injectable } from '@angular/core';
import { BehaviorSubject } from 'rxjs';

export interface StudentState {
  studentId: string;
  language: string;
  currentSubject: string;
  currentTopic: string;
}

@Injectable({ providedIn: 'root' })
export class StudentService {
  private readonly STORAGE_KEY = 'ai_guru_student';

  private defaultState: StudentState = {
    studentId: this.generateId(),
    language: 'English',
    currentSubject: '',
    currentTopic: '',
  };

  state$ = new BehaviorSubject<StudentState>(this.loadState());

  get state(): StudentState {
    return this.state$.value;
  }

  update(patch: Partial<StudentState>): void {
    const next = { ...this.state$.value, ...patch };
    this.state$.next(next);
    localStorage.setItem(this.STORAGE_KEY, JSON.stringify(next));
  }

  private loadState(): StudentState {
    try {
      const stored = localStorage.getItem(this.STORAGE_KEY);
      return stored ? JSON.parse(stored) : this.defaultState;
    } catch {
      return this.defaultState;
    }
  }

  private generateId(): string {
    return 'student_' + Math.random().toString(36).substring(2, 10);
  }
}
