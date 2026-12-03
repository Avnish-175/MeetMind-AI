import { Route, Routes } from 'react-router-dom';
import {
  Settings,
} from 'lucide-react';
import { MainLayout } from '../components/layout/MainLayout';
import { PlaceholderPage } from '../components/common/PlaceholderPage';
import { ProtectedRoute } from '../components/auth/ProtectedRoute';
import { PublicOnlyRoute } from '../components/auth/PublicOnlyRoute';
import { LoginPage } from '../pages/auth/LoginPage';
import { RegisterPage } from '../pages/auth/RegisterPage';
import { DashboardPage } from '../pages/dashboard/DashboardPage';
import { MeetingsPage } from '../pages/meetings/MeetingsPage';
import { MeetingDetailPage } from '../pages/meetings/MeetingDetailPage';
import { ChatPage } from '../pages/chat/ChatPage';
import { TasksPage } from '../pages/tasks/TasksPage';
import { CalendarPage } from '../pages/calendar/CalendarPage';
import { NotesPage } from '../pages/notes/NotesPage';

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route element={<MainLayout />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/meetings" element={<MeetingsPage />} />
        <Route path="/meetings/:meetingId" element={<MeetingDetailPage />} />
        <Route path="/chat" element={<ChatPage />} />
        <Route path="/calendar" element={<CalendarPage />} />
        <Route path="/tasks" element={<TasksPage />} />
        <Route path="/notes" element={<NotesPage />} />
        <Route
          path="/settings"
          element={
            <PlaceholderPage
              title="Settings"
              description="Configure local-first storage paths, AI model preferences, and application behavior."
              icon={Settings}
            />
          }
        />
        </Route>
      </Route>
    </Routes>
  );
}
