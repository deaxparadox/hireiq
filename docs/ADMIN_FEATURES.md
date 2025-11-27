# Admin Features Roadmap

## Implemented (Phases 1 & 2)

### User Management
- **Endpoint:** `GET /admin/users`
- **Frontend:** `/admin/users`
- **Features:**
  - View all users with email, role, created date, last sign-in
  - Search users by email
  - Filter by role (all/admin/user)
  - Change user roles (Make Admin / Remove Admin)

### Audit Logs
- **Endpoint:** `GET /admin/audit-logs`
- **Frontend:** `/admin/audit-logs`
- **Features:**
  - View all admin actions with timestamps
  - Filter by action type (role changes, deletions, creations)
  - Search by actor email
  - Pagination support
  - IP address tracking

### Admin Dashboard
- **Endpoint:** `GET /admin/analytics`
- **Frontend:** `/admin`
- **Features:**
  - Total users count
  - Admin vs regular user breakdown
  - Active users (last 7 days)
  - New users (last 7 days)
  - Total audit events
  - System status (database, debug mode)
  - Recent activity feed

---

## Future Features (Phase 3)

### 1. Content Moderation Tools
- Review/flag user-generated content
- Manage reported content
- Content approval workflows
- Automated content filtering

### 2. System Configuration Panel
- Toggle feature flags (enable/disable features)
- Adjust system settings from UI
- Manage API rate limits
- Configure LLM parameters (temperature, model selection)

### 3. Bulk User Operations
- Bulk role assignment (select multiple users, assign role)
- Bulk user deletion with confirmation
- Bulk password reset triggers
- Mass notification sending

### 4. Export Functionality
- Export user data to CSV/JSON
- Export audit logs for compliance
- Generate usage reports
- Scheduled report generation

### 5. Email Notification Management
- Configure email templates
- Manage notification preferences per user
- View email delivery status/logs
- Test email sending

### 6. Advanced Analytics
- User engagement metrics
- Conversation analytics (messages per session, topics)
- Search pattern analysis
- Company match success rates
- Retention metrics

### 7. Support Tools
- View user conversation history (with consent)
- Impersonate user for debugging (with audit trail)
- Direct message to users
- Support ticket integration

---

## API Endpoints Reference

### Existing Admin Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/admin/users` | List all users with roles |
| GET | `/admin/audit-logs` | View audit log history |
| GET | `/admin/analytics` | Dashboard statistics |
| POST | `/admin/set-role` | Change user role |
| GET | `/admin/migration-status` | Database migration status |

### Proposed Future Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/admin/config` | Get system configuration |
| PUT | `/admin/config` | Update system configuration |
| POST | `/admin/users/bulk-role` | Bulk role assignment |
| GET | `/admin/export/users` | Export users to CSV/JSON |
| GET | `/admin/export/audit-logs` | Export audit logs |
| GET | `/admin/analytics/detailed` | Detailed analytics |

---

## Implementation Notes

### Security Considerations
- All admin endpoints require `role: admin` in Supabase app_metadata
- Audit logging for all admin actions
- Rate limiting on sensitive operations
- IP whitelisting option for admin access

### Database Requirements
- Audit logs currently stored in-memory (consider persistent storage for production)
- User roles stored in Supabase app_metadata
- Consider separate admin_settings table for configuration
