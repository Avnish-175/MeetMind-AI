export type TaskPriority = 'Low' | 'Medium' | 'High' | 'Urgent';
export type TaskStatus = 'Todo' | 'In Progress' | 'Completed';
export type TaskSourceType = 'Manual' | 'Meeting';

export interface Subtask {
  id: number;
  task_id: number;
  title: string;
  is_completed: boolean;
  created_at: string;
  updated_at: string;
}

export interface Task {
  id: number;
  user_id: number;
  title: string;
  description: string | null;
  priority: TaskPriority;
  status: TaskStatus;
  due_date: string | null;
  source_type: TaskSourceType;
  meeting_id: number | null;
  meeting_action_item_id: string | null;
  meeting_title: string | null;
  subtasks: Subtask[];
  created_at: string;
  updated_at: string;
}

export interface TaskSummaryCounts {
  total: number;
  todo: number;
  in_progress: number;
  completed: number;
  overdue: number;
}

export interface TaskListResponse {
  items: Task[];
  total: number;
  counts: TaskSummaryCounts;
}

export interface CreateTaskPayload {
  title: string;
  description?: string | null;
  priority?: TaskPriority;
  status?: TaskStatus;
  due_date?: string | null;
  source_type?: TaskSourceType;
  meeting_id?: number | null;
  meeting_action_item_id?: string | null;
  subtasks?: Array<{ title: string; is_completed?: boolean }>;
}

export interface UpdateTaskPayload {
  title?: string;
  description?: string | null;
  priority?: TaskPriority;
  status?: TaskStatus;
  due_date?: string | null;
  clear_due_date?: boolean;
}

export interface TaskFilterParams {
  status?: TaskStatus | '';
  priority?: TaskPriority | '';
  source_type?: TaskSourceType | '';
  meeting_id?: number;
  overdue_only?: boolean;
  search?: string;
  sort_by?: 'created_at' | 'due_date' | 'priority';
  sort_order?: 'asc' | 'desc';
  limit?: number;
  offset?: number;
}
