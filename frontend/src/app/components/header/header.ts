import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';
import { ApiService } from '../../services/api.service';
import { StudentService } from '../../services/student.service';
import { AppLanguage } from '../../models/api.models';

@Component({
  selector: 'app-header',
  standalone: true,
  imports: [CommonModule, RouterModule],
  templateUrl: './header.html',
  styleUrls: ['./header.scss'],
})
export class HeaderComponent implements OnInit {
  isOnline = false;
  currentLanguage: AppLanguage = 'English';

  languages: AppLanguage[] = [
    'English', 'Hindi', 'Tamil', 'Bengali', 'Telugu', 'Marathi'
  ];

  constructor(
    private api: ApiService,
    private studentSvc: StudentService,
  ) {}

  ngOnInit(): void {
    // Load language from student state
    this.currentLanguage = this.studentSvc.state.language as AppLanguage;

    // Poll backend health every 10 seconds
    this.checkHealth();
    setInterval(() => this.checkHealth(), 10_000);
  }

  onLanguageChange(event: Event): void {
    const lang = (event.target as HTMLSelectElement).value as AppLanguage;
    this.currentLanguage = lang;
    this.studentSvc.update({ language: lang });
  }

  private checkHealth(): void {
    this.api.checkHealth().subscribe({
      next:  () => { this.isOnline = true; },
      error: () => { this.isOnline = false; },
    });
  }
}
