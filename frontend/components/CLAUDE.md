# CLAUDE.md - Frontend Components

This file provides guidance to Claude Code (claude.ai/code) when working with the frontend components module, which contains React components for the career advisor bot interface.

## Module Overview

The `frontend/components/` module contains React components built with Next.js 15, TypeScript, and Tailwind CSS. These components provide the user interface for the career advisor bot, including chat functionality, company displays, profile management, and portfolio generation.

## Component Organization

### Directory Structure

```
components/
├── chat/               # Chat interface components
├── companies/          # Company display components  
├── layout/            # Layout and navigation components
├── portfolio/         # Portfolio generation and display
├── profile/           # User profile management
├── sidebar/           # Navigation sidebar
└── ui/               # Reusable UI components
```

### Chat Components (`chat/`)

#### ChatInterface.tsx
Main chat interface component that orchestrates the conversation flow.

**Key Features:**
- Message history display
- Real-time typing indicators
- Integration with backend chat API
- State management for conversation context
- Company panel integration

**Props:**
```typescript
interface ChatInterfaceProps {
  sessionId?: string;
  initialMessages?: Message[];
  onCompaniesUpdate?: (companies: Company[]) => void;
}
```

**Usage:**
```typescript
import ChatInterface from '@/components/chat/ChatInterface';

export default function ChatPage() {
  const handleCompaniesUpdate = (companies: Company[]) => {
    // Handle company updates for side panel
  };

  return (
    <ChatInterface 
      sessionId={sessionId}
      onCompaniesUpdate={handleCompaniesUpdate}
    />
  );
}
```

#### MessageBubble.tsx
Individual message display component with support for different message types.

**Features:**
- User and bot message styling
- Message timestamp display
- Typing animation for bot responses
- Action buttons for interactive messages

**Props:**
```typescript
interface MessageBubbleProps {
  message: {
    content: string;
    role: 'user' | 'assistant';
    timestamp: Date;
    type?: 'text' | 'company_list' | 'clarification';
  };
  isTyping?: boolean;
  showTimestamp?: boolean;
}
```

#### ChatInput.tsx
Message input component with send functionality.

**Features:**
- Multi-line text input
- Send button with keyboard shortcuts
- Character limit indicators
- Input validation
- Auto-focus and auto-resize

**Props:**
```typescript
interface ChatInputProps {
  onSendMessage: (message: string) => void;
  disabled?: boolean;
  placeholder?: string;
  maxLength?: number;
}
```

#### Other Chat Components
- **ActionBar.tsx** - Chat action buttons and controls
- **TypingIndicator.tsx** - Visual typing indicator
- **WelcomeCard.tsx** - Welcome message and quick actions
- **MessageActions.tsx** - Message-specific actions (copy, share, etc.)
- **BreadcrumbsMenu.tsx** - Navigation breadcrumbs for chat context

### Company Components (`companies/`)

#### CompaniesPanel.tsx
Side panel component for displaying search results and company information.

**Features:**
- Company list with filtering and sorting
- Company detail views
- Integration with chat interface
- Responsive design for different screen sizes
- Save/bookmark functionality

**Props:**
```typescript
interface CompaniesPanelProps {
  companies: Company[];
  isVisible: boolean;
  onCompanySelect?: (company: Company) => void;
  searchContext?: SearchContext;
  filters?: CompanyFilters;
}
```

**Usage:**
```typescript
import CompaniesPanel from '@/components/companies/CompaniesPanel';

export default function MainLayout() {
  const [companies, setCompanies] = useState<Company[]>([]);
  
  const handleCompanySelect = (company: Company) => {
    // Handle company selection
  };

  return (
    <div className="flex">
      <ChatInterface onCompaniesUpdate={setCompanies} />
      <CompaniesPanel 
        companies={companies}
        isVisible={companies.length > 0}
        onCompanySelect={handleCompanySelect}
      />
    </div>
  );
}
```

### Layout Components (`layout/`)

#### MainLayout.tsx
Primary application layout component that orchestrates all major sections.

**Features:**
- Responsive layout with sidebar and main content
- Authentication state management
- Global state providers
- Navigation coordination
- Theme management

**Structure:**
```typescript
interface MainLayoutProps {
  children?: React.ReactNode;
  user?: User;
  theme?: 'light' | 'dark';
}

export default function MainLayout({ children, user, theme }: MainLayoutProps) {
  return (
    <div className="app-layout">
      <Sidebar user={user} />
      <main className="main-content">
        <ChatInterface />
        <CompaniesPanel />
      </main>
      {children}
    </div>
  );
}
```

### Profile Components (`profile/`)

#### ProfileModal.tsx
Modal component for user profile management and editing.

**Features:**
- Profile form with validation
- Pending suggestions display and approval
- Profile completion indicators
- Save/cancel functionality
- Real-time validation feedback

**Props:**
```typescript
interface ProfileModalProps {
  isOpen: boolean;
  onClose: () => void;
  profile?: UserProfile;
  pendingSuggestions?: ProfileSuggestion[];
  onProfileUpdate?: (profile: UserProfile) => void;
  onSuggestionApproval?: (suggestionId: string, approved: boolean) => void;
}
```

**Usage:**
```typescript
import ProfileModal from '@/components/profile/ProfileModal';

export default function App() {
  const [isProfileOpen, setIsProfileOpen] = useState(false);
  
  const handleProfileUpdate = async (profile: UserProfile) => {
    // Update profile via API
    await updateUserProfile(profile);
    setIsProfileOpen(false);
  };

  return (
    <>
      <button onClick={() => setIsProfileOpen(true)}>
        Edit Profile
      </button>
      
      <ProfileModal
        isOpen={isProfileOpen}
        onClose={() => setIsProfileOpen(false)}
        profile={userProfile}
        pendingSuggestions={pendingSuggestions}
        onProfileUpdate={handleProfileUpdate}
      />
    </>
  );
}
```

### Portfolio Components (`portfolio/`)

#### PortfolioRenderer.tsx
Dynamic portfolio rendering component that adapts to different templates.

**Features:**
- Multiple template support (Engineer, Manager, Designer, Dynamic)
- Server-side and client-side rendering
- PDF export functionality
- Customizable styling
- Real-time preview updates

**Props:**
```typescript
interface PortfolioRendererProps {
  portfolio: Portfolio;
  template: 'engineer' | 'manager' | 'designer' | 'dynamic';
  editable?: boolean;
  onUpdate?: (portfolio: Portfolio) => void;
  exportOptions?: ExportOptions;
}
```

#### Portfolio Templates (`portfolio/templates/`)

**EngineerTemplate.tsx**
- Technical skills emphasis
- Project showcases
- Code samples and repositories
- Technical certifications

**ManagerTemplate.tsx**
- Leadership experience focus
- Team achievements
- Strategic initiatives
- Management philosophy

**DesignerTemplate.tsx**
- Visual portfolio layout
- Project galleries
- Design process showcase
- Creative tools expertise

**DynamicTemplate.tsx**
- Adapts based on user profile
- Machine learning-driven layout
- Contextual section ordering
- Personalized content emphasis

### Sidebar Components (`sidebar/`)

#### Sidebar.tsx
Navigation sidebar with user controls and menu options.

**Features:**
- User authentication status
- Profile quick access
- Conversation history
- Settings and preferences
- Responsive collapse/expand

**Props:**
```typescript
interface SidebarProps {
  user?: User;
  conversations?: Conversation[];
  activeConversationId?: string;
  onConversationSelect?: (id: string) => void;
  onNewConversation?: () => void;
}
```

### UI Components (`ui/`)

#### LoadingSpinner.tsx
Reusable loading indicator component.

**Props:**
```typescript
interface LoadingSpinnerProps {
  size?: 'small' | 'medium' | 'large';
  color?: string;
  message?: string;
}
```

## Component Development Patterns

### Creating New Components

1. **Create the component file**:

```typescript
// components/my-feature/MyComponent.tsx
'use client';

import React, { useState, useEffect } from 'react';
import { User, ApiResponse } from '@/types';

interface MyComponentProps {
  title: string;
  data?: any[];
  onAction?: (item: any) => void;
  className?: string;
  children?: React.ReactNode;
}

export default function MyComponent({ 
  title, 
  data = [], 
  onAction, 
  className = '',
  children 
}: MyComponentProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // Component initialization logic
  }, []);

  const handleAction = async (item: any) => {
    try {
      setLoading(true);
      setError(null);
      
      // Perform action
      await onAction?.(item);
      
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  if (error) {
    return (
      <div className="error-state p-4 text-red-600">
        <p>Error: {error}</p>
        <button onClick={() => setError(null)} className="mt-2 btn-secondary">
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className={`my-component ${className}`}>
      <h2 className="text-xl font-semibold mb-4">{title}</h2>
      
      {loading ? (
        <div className="loading-state">
          <LoadingSpinner message="Loading..." />
        </div>
      ) : (
        <div className="content">
          {data.length > 0 ? (
            <ul className="space-y-2">
              {data.map((item, index) => (
                <li 
                  key={item.id || index}
                  className="item p-3 border rounded hover:bg-gray-50"
                >
                  <span>{item.name || item.title}</span>
                  <button
                    onClick={() => handleAction(item)}
                    className="ml-auto btn-primary"
                  >
                    Action
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <div className="empty-state text-gray-500 text-center py-8">
              <p>No data available</p>
            </div>
          )}
        </div>
      )}
      
      {children}
    </div>
  );
}
```

2. **Add component styles** (if using CSS modules):

```css
/* components/my-feature/MyComponent.module.css */
.myComponent {
  @apply container mx-auto p-4;
}

.loadingState {
  @apply flex justify-center items-center py-8;
}

.errorState {
  @apply bg-red-50 border border-red-200 rounded-md;
}

.emptyState {
  @apply bg-gray-50 border border-gray-200 rounded-md;
}

.item {
  @apply flex justify-between items-center;
}

.item:hover {
  @apply bg-blue-50 border-blue-200;
}
```

3. **Create component tests**:

```typescript
// components/my-feature/__tests__/MyComponent.test.tsx
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import MyComponent from '../MyComponent';

const mockData = [
  { id: '1', name: 'Item 1' },
  { id: '2', name: 'Item 2' }
];

describe('MyComponent', () => {
  it('renders with title', () => {
    render(<MyComponent title="Test Component" />);
    expect(screen.getByText('Test Component')).toBeInTheDocument();
  });

  it('displays data items', () => {
    render(<MyComponent title="Test" data={mockData} />);
    
    expect(screen.getByText('Item 1')).toBeInTheDocument();
    expect(screen.getByText('Item 2')).toBeInTheDocument();
  });

  it('calls onAction when button clicked', async () => {
    const mockOnAction = jest.fn();
    render(
      <MyComponent 
        title="Test" 
        data={mockData} 
        onAction={mockOnAction} 
      />
    );
    
    const actionButton = screen.getAllByText('Action')[0];
    fireEvent.click(actionButton);
    
    await waitFor(() => {
      expect(mockOnAction).toHaveBeenCalledWith(mockData[0]);
    });
  });

  it('displays empty state when no data', () => {
    render(<MyComponent title="Test" data={[]} />);
    expect(screen.getByText('No data available')).toBeInTheDocument();
  });

  it('handles loading state', () => {
    render(<MyComponent title="Test" />);
    // Test loading states if applicable
  });
});
```

### State Management Patterns

#### Local State with useState

```typescript
function MyComponent() {
  const [data, setData] = useState<Item[]>([]);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState({
    search: '',
    category: 'all'
  });

  const handleFilterChange = (newFilters: typeof filters) => {
    setFilters(newFilters);
    // Trigger data refetch
    fetchData(newFilters);
  };

  return (
    // Component JSX
  );
}
```

#### Context for Global State

```typescript
// contexts/AppContext.tsx
import { createContext, useContext, useReducer } from 'react';

interface AppState {
  user: User | null;
  companies: Company[];
  conversations: Conversation[];
}

interface AppContextType {
  state: AppState;
  dispatch: React.Dispatch<AppAction>;
}

const AppContext = createContext<AppContextType | undefined>(undefined);

export function useAppContext() {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error('useAppContext must be used within AppProvider');
  }
  return context;
}

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [state, dispatch] = useReducer(appReducer, initialState);

  return (
    <AppContext.Provider value={{ state, dispatch }}>
      {children}
    </AppContext.Provider>
  );
}

// In components
function MyComponent() {
  const { state, dispatch } = useAppContext();
  
  const handleUpdate = (data: any) => {
    dispatch({ type: 'UPDATE_DATA', payload: data });
  };

  return <div>{/* Component JSX */}</div>;
}
```

#### Custom Hooks for Shared Logic

```typescript
// hooks/useApi.ts
import { useState, useCallback } from 'react';

interface UseApiResult<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
  execute: (params?: any) => Promise<void>;
}

export function useApi<T>(apiCall: (params?: any) => Promise<T>): UseApiResult<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const execute = useCallback(async (params?: any) => {
    try {
      setLoading(true);
      setError(null);
      const result = await apiCall(params);
      setData(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  }, [apiCall]);

  return { data, loading, error, execute };
}

// Usage in components
function MyComponent() {
  const { data: companies, loading, error, execute: fetchCompanies } = useApi(
    (filters) => api.searchCompanies(filters)
  );

  useEffect(() => {
    fetchCompanies({ industry: 'tech' });
  }, [fetchCompanies]);

  return (
    <div>
      {loading && <LoadingSpinner />}
      {error && <ErrorMessage error={error} />}
      {companies && <CompanyList companies={companies} />}
    </div>
  );
}
```

### API Integration Patterns

#### API Client Setup

```typescript
// lib/api.ts
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

class ApiClient {
  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const url = `${API_BASE_URL}${endpoint}`;
    
    const config: RequestInit = {
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
      ...options,
    };

    // Add auth token if available
    const token = localStorage.getItem('auth_token');
    if (token) {
      config.headers = {
        ...config.headers,
        Authorization: `Bearer ${token}`,
      };
    }

    const response = await fetch(url, config);

    if (!response.ok) {
      throw new Error(`API Error: ${response.status} ${response.statusText}`);
    }

    return response.json();
  }

  async get<T>(endpoint: string): Promise<T> {
    return this.request<T>(endpoint);
  }

  async post<T>(endpoint: string, data: any): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // Chat API methods
  async initializeChat(sessionId?: string): Promise<ChatInitResponse> {
    return this.post('/chat/initialize', { session_id: sessionId });
  }

  async sendMessage(message: string, sessionId: string): Promise<ChatResponse> {
    return this.post('/chat', { content: message, session_id: sessionId });
  }

  async approveProfileSuggestion(
    suggestionId: string, 
    sessionId: string, 
    approved: boolean
  ): Promise<any> {
    return this.post('/profile/approve-suggestion', {
      suggestion_id: suggestionId,
      session_id: sessionId,
      approved,
    });
  }
}

export const api = new ApiClient();
```

#### Component API Integration

```typescript
// components/chat/ChatInterface.tsx
import { api } from '@/lib/api';
import { useApi } from '@/hooks/useApi';

export default function ChatInterface({ sessionId: initialSessionId }: ChatInterfaceProps) {
  const [sessionId, setSessionId] = useState(initialSessionId);
  const [messages, setMessages] = useState<Message[]>([]);
  
  const { 
    loading: sendingMessage, 
    execute: sendMessage 
  } = useApi(api.sendMessage);

  const handleSendMessage = async (content: string) => {
    if (!sessionId) return;

    // Add user message immediately
    const userMessage: Message = {
      role: 'user',
      content,
      timestamp: new Date(),
    };
    setMessages(prev => [...prev, userMessage]);

    try {
      // Send to API
      const response = await sendMessage(content, sessionId);
      
      // Add bot response
      const botMessage: Message = {
        role: 'assistant',
        content: response.message,
        timestamp: new Date(),
      };
      setMessages(prev => [...prev, botMessage]);

      // Handle any companies in response
      if (response.panel_data?.companies) {
        onCompaniesUpdate?.(response.panel_data.companies);
      }

    } catch (error) {
      console.error('Failed to send message:', error);
      // Handle error state
    }
  };

  return (
    <div className="chat-interface">
      <div className="messages">
        {messages.map((message, index) => (
          <MessageBubble key={index} message={message} />
        ))}
        {sendingMessage && <TypingIndicator />}
      </div>
      
      <ChatInput 
        onSendMessage={handleSendMessage}
        disabled={sendingMessage}
      />
    </div>
  );
}
```

## Styling and Theme Management

### Tailwind CSS Classes

```typescript
// Common utility classes used throughout components
const styles = {
  // Layout
  container: 'max-w-7xl mx-auto px-4 sm:px-6 lg:px-8',
  flexBetween: 'flex justify-between items-center',
  flexCenter: 'flex justify-center items-center',
  
  // Buttons
  btnPrimary: 'bg-blue-600 hover:bg-blue-700 text-white font-medium py-2 px-4 rounded-lg transition-colors',
  btnSecondary: 'bg-gray-200 hover:bg-gray-300 text-gray-700 font-medium py-2 px-4 rounded-lg transition-colors',
  
  // Cards
  card: 'bg-white shadow-md rounded-lg border border-gray-200',
  cardHover: 'hover:shadow-lg hover:border-gray-300 transition-all duration-200',
  
  // Forms
  input: 'w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500',
  label: 'block text-sm font-medium text-gray-700 mb-1',
  
  // Status states
  success: 'text-green-600 bg-green-50 border-green-200',
  error: 'text-red-600 bg-red-50 border-red-200',
  warning: 'text-yellow-600 bg-yellow-50 border-yellow-200',
};
```

### Responsive Design Patterns

```typescript
// Responsive breakpoints using Tailwind
function ResponsiveComponent() {
  return (
    <div className="
      grid 
      grid-cols-1 
      sm:grid-cols-2 
      lg:grid-cols-3 
      xl:grid-cols-4 
      gap-4 
      p-4
    ">
      {/* Grid items adapt to screen size */}
    </div>
  );
}

// Mobile-first responsive sidebar
function Sidebar() {
  const [isOpen, setIsOpen] = useState(false);
  
  return (
    <>
      {/* Mobile menu button */}
      <button
        className="md:hidden p-2"
        onClick={() => setIsOpen(!isOpen)}
      >
        Menu
      </button>
      
      {/* Sidebar */}
      <aside className={`
        fixed md:static
        inset-y-0 left-0
        w-64 bg-white
        transform transition-transform duration-300
        ${isOpen ? 'translate-x-0' : '-translate-x-full'}
        md:translate-x-0
        z-50 md:z-auto
      `}>
        {/* Sidebar content */}
      </aside>
    </>
  );
}
```

## Component Testing

### Testing Setup

```typescript
// jest.config.js
const nextJest = require('next/jest');

const createJestConfig = nextJest({
  dir: './',
});

const customJestConfig = {
  setupFilesAfterEnv: ['<rootDir>/jest.setup.js'],
  testEnvironment: 'jsdom',
  moduleNameMapping: {
    '^@/(.*)$': '<rootDir>/$1',
  },
};

module.exports = createJestConfig(customJestConfig);

// jest.setup.js
import '@testing-library/jest-dom';
```

### Component Testing Examples

```typescript
// __tests__/ChatInterface.test.tsx
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { rest } from 'msw';
import { setupServer } from 'msw/node';
import ChatInterface from '../ChatInterface';

const server = setupServer(
  rest.post('/api/chat', (req, res, ctx) => {
    return res(ctx.json({
      message: 'Hello, how can I help you?',
      session_id: 'test-session',
      extracted_fields: {},
      profile_completion: {},
      pending_suggestions: []
    }));
  })
);

beforeAll(() => server.listen());
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

describe('ChatInterface', () => {
  it('sends and displays messages', async () => {
    render(<ChatInterface />);
    
    const input = screen.getByPlaceholderText(/type a message/i);
    const sendButton = screen.getByRole('button', { name: /send/i });
    
    fireEvent.change(input, { target: { value: 'Hello' } });
    fireEvent.click(sendButton);
    
    // Wait for user message to appear
    await waitFor(() => {
      expect(screen.getByText('Hello')).toBeInTheDocument();
    });
    
    // Wait for bot response
    await waitFor(() => {
      expect(screen.getByText('Hello, how can I help you?')).toBeInTheDocument();
    });
  });

  it('handles API errors gracefully', async () => {
    server.use(
      rest.post('/api/chat', (req, res, ctx) => {
        return res(ctx.status(500), ctx.json({ error: 'Server error' }));
      })
    );

    render(<ChatInterface />);
    
    const input = screen.getByPlaceholderText(/type a message/i);
    fireEvent.change(input, { target: { value: 'Hello' } });
    fireEvent.click(screen.getByRole('button', { name: /send/i }));
    
    await waitFor(() => {
      expect(screen.getByText(/error/i)).toBeInTheDocument();
    });
  });
});
```

## Best Practices

1. **Component Structure**: Keep components focused and single-purpose
2. **Props Interface**: Define clear TypeScript interfaces for all props
3. **Error Handling**: Implement error boundaries and graceful error states
4. **Performance**: Use React.memo for expensive components, useMemo/useCallback for expensive operations
5. **Accessibility**: Include proper ARIA labels and keyboard navigation
6. **Testing**: Write comprehensive tests for component behavior
7. **State Management**: Use appropriate state management (local state vs global state)
8. **API Integration**: Separate API logic into custom hooks or services
9. **Styling**: Use consistent CSS classes and responsive design patterns
10. **Documentation**: Document component props, usage, and examples

## Common Component Tasks

### Adding New Features

1. Identify the appropriate component directory
2. Create component with TypeScript interface
3. Implement error handling and loading states
4. Add responsive styling with Tailwind CSS
5. Write comprehensive tests
6. Update parent components to integrate new feature

### Integrating with Backend API

1. Define API client methods in `lib/api.ts`
2. Create custom hooks for API operations
3. Handle loading, success, and error states
4. Implement proper error messaging
5. Add optimistic updates where appropriate

### Improving Performance

1. Use React.memo for components that re-render frequently
2. Implement virtualization for large lists
3. Lazy load components that aren't immediately needed
4. Optimize images and assets
5. Use proper dependency arrays in useEffect and useCallback