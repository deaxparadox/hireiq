# Admin Access Guide

This document explains how to grant admin access to users in the Career Advisor Platform.

## Overview

The app uses **Role-Based Access Control (RBAC)** with roles stored securely in Supabase `app_metadata`. This ensures:
- Roles cannot be modified by users (only backend with service key can change them)
- Role is embedded in JWT token for secure verification
- Frontend reads role from backend API, not directly from database

## User Roles

| Role | Access Level |
|------|--------------|
| `user` | Default role. Can use chat, profile, saved companies |
| `admin` | Everything above + Admin Actions (Manage Companies, View Analytics, System Health) |

## How to Make a User Admin

### Option 1: Browser Console (Easiest)

1. **Log in** to the app at http://localhost:3000
2. **Open browser console** (Right-click → Inspect → Console)
3. **Paste this code** and press Enter:

```javascript
// Make current logged-in user an admin
const session = JSON.parse(localStorage.getItem('sb-ubvemwclulrhayyaxmnk-auth-token'));
if (session) {
  fetch('http://localhost:8000/admin/set-role', {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${session.access_token}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      target_user_id: session.user.id,
      role: 'admin'
    })
  }).then(r => r.json()).then(d => console.log('Result:', d));
} else {
  console.log('Please log in first!');
}
```

4. **Refresh the page** - Admin Actions will now appear in Account dropdown

### Option 2: cURL Command

```bash
# Replace YOUR_ACCESS_TOKEN and YOUR_USER_ID with actual values
curl -X POST http://localhost:8000/admin/set-role \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"target_user_id": "YOUR_USER_ID", "role": "admin"}'
```

### Option 3: Supabase Dashboard (Direct Database)

1. Go to Supabase Dashboard → Authentication → Users
2. Find the user you want to make admin
3. Click on the user → Edit user
4. In "App Metadata" field, add:
```json
{
  "role": "admin"
}
```
5. Save changes

## How to Revoke Admin Access

Use the same methods above, but set `role` to `"user"` instead of `"admin"`.

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/user/role` | GET | Get current user's role (requires auth) |
| `/admin/set-role` | POST | Set a user's role (admin only, or debug mode) |

### GET /user/role

Returns the current user's role.

**Response:**
```json
{
  "role": "admin",
  "user_id": "uuid-here",
  "source": "app_metadata"
}
```

### POST /admin/set-role

Set a user's role. Only admins can use this (or anyone in debug mode).

**Request Body:**
```json
{
  "target_user_id": "uuid-of-user-to-update",
  "role": "admin"  // or "user"
}
```

**Response:**
```json
{
  "success": true,
  "user_id": "uuid-here",
  "role": "admin",
  "message": "Role set to 'admin' successfully"
}
```

## Security Notes

1. **Service Key Required**: The backend uses `SUPABASE_SERVICE_ROLE_KEY` to modify `app_metadata`. Never expose this key to the frontend.

2. **Debug Mode**: In debug mode (`DEBUG=true`), any authenticated user can set roles. In production, only existing admins can set roles.

3. **JWT Verification**: The role is stored in Supabase `app_metadata` which is embedded in the JWT. The frontend calls `/user/role` to get the role securely from the backend.

4. **No Frontend Tampering**: Even if someone modifies the frontend code, the backend enforces role checks on protected endpoints.

## Troubleshooting

### "Role not showing after setting"
- Refresh the page after setting the role
- Check browser console for the `fetchUserRole` response

### "Failed to set role"
- Make sure you're logged in
- Check if `SUPABASE_SERVICE_ROLE_KEY` is set in `.env`
- Check backend logs for errors

### "Admin Actions not appearing"
- Verify role was set: Check browser console for `User role fetched: admin`
- Hard refresh: Cmd+Shift+R (Mac) or Ctrl+Shift+R (Windows)
