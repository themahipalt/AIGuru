import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router } from '@angular/router';
import { ApiService } from '../../services/api.service';
import { StudentService } from '../../services/student.service';
import { ProgressResponse } from '../../models/api.models';

interface TopicRow {
  name: string;
  mastery: number;
  attempts: number;
  last_score: number;
  last_studied: string;
}

@Component({
  selector: 'app-progress',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './progress.html',
  styleUrls: ['./progress.scss'],
})
export class ProgressComponent implements OnInit {
  progress: ProgressResponse | null = null;
  isLoading = true;
  nextTopic = '';

  constructor(
    private api: ApiService,
    private studentSvc: StudentService,
    private router: Router,
  ) {}

  ngOnInit(): void {
    this.loadProgress();
  }

  loadProgress(): void {
    this.isLoading = true;
    const id = this.studentSvc.state.studentId;

    this.api.getProgress(id).subscribe({
      next: data => {
        this.progress = data;
        this.isLoading = false;
        this.setNextTopic(data);
      },
      error: () => {
        this.isLoading = false;
        this.progress = null;
      },
    });
  }

  get topicList(): TopicRow[] {
    if (!this.progress?.topics) return [];
    return Object.entries(this.progress.topics).map(([name, data]) => ({
      name,
      mastery: data.mastery,
      attempts: data.attempts,
      last_score: data.last_score,
      last_studied: data.last_studied,
    })).sort((a, b) => a.mastery - b.mastery); // Weakest first
  }

  get topicCount(): number {
    return this.topicList.length;
  }

  studyWeakArea(area: string): void {
    this.router.navigate(['/chat'], {
      queryParams: { q: `Help me understand ${area} — I'm struggling with it.` }
    });
  }

  quizOnTopic(topic: string): void {
    this.studentSvc.update({ currentTopic: topic });
    this.router.navigate(['/quiz'], { queryParams: { topic } });
  }

  askAbout(topic: string): void {
    this.router.navigate(['/chat'], {
      queryParams: { q: `Teach me about ${topic}` }
    });
  }

  startQuiz(topic: string): void {
    this.router.navigate(['/quiz'], { queryParams: { topic } });
  }

  goToChat(): void { this.router.navigate(['/chat']); }
  goToQuiz(): void { this.router.navigate(['/quiz']); }

  confirmReset(): void {
    if (confirm('Reset all learning progress? This cannot be undone.')) {
      this.api.resetProgress(this.studentSvc.state.studentId).subscribe({
        next: () => this.loadProgress(),
        error: () => alert('Could not reset progress.'),
      });
    }
  }

  private setNextTopic(data: ProgressResponse): void {
    if (data.weak_areas.length > 0) {
      this.nextTopic = data.weak_areas[0];
    } else if (this.topicList.length === 0) {
      this.nextTopic = 'Photosynthesis';
    } else {
      // Suggest unvisited topic from curriculum
      const visited = new Set(Object.keys(data.topics));
      const curriculum = [
        'photosynthesis', 'newton_laws', 'french_revolution',
        'algebra', 'indian_constitution', 'python_basics',
        'chemical_reactions', 'acids_bases',
      ];
      this.nextTopic = curriculum.find(t => !visited.has(t)) ?? 'revision';
    }
  }
}
