# Frontend Setup Guide

## Quick Start

1. **Navigate to frontend directory:**
   ```bash
   cd frontend
   ```

2. **Install dependencies:**
   ```bash
   npm install
   ```

3. **Start the development server:**
   ```bash
   npm run dev
   ```

4. **Access the application:**
   - Open http://localhost:3000 in your browser

## Prerequisites

- Node.js 16+ and npm
- Backend API running on http://localhost:8000

## Environment Configuration

The frontend is configured to connect to `http://localhost:8000` by default. To change this:

1. Create a `.env` file in the `frontend` directory:
   ```
   VITE_API_URL=http://localhost:8000
   ```

2. Or modify `vite.config.js` proxy settings

## Features

### 🏨 Front Desk
- **Location:** `/front-desk` or `/`
- **Features:**
  - Quick service search
  - Real-time upsell suggestions
  - Service details with pricing
  - Match scores for recommendations

### 🎩 Concierge Dashboard
- **Location:** `/concierge`
- **Features:**
  - Browse all available services
  - Filter by category
  - View AI-powered recommendations
  - See which recommendation method was used (content-based or co-occurrence)

### 📞 Call Center
- **Location:** `/call-center`
- **Features:**
  - Generate call scripts automatically
  - Upsell opportunity suggestions
  - Copy scripts to clipboard
  - Service details for talking points

## Building for Production

```bash
npm run build
```

The built files will be in the `dist` directory.

## Project Structure

```
frontend/
├── src/
│   ├── api/
│   │   └── client.js          # API client functions
│   ├── components/
│   │   ├── CallCenter/        # Call center components
│   │   ├── Concierge/         # Concierge dashboard components
│   │   ├── FrontDesk/          # Front desk components
│   │   └── Shared/             # Shared layout components
│   ├── styles/
│   │   └── main.css            # Global styles
│   ├── App.jsx                 # Main app component with routing
│   └── main.jsx                # Entry point
├── index.html
├── package.json
└── vite.config.js
```

## Troubleshooting

### CORS Errors
If you see CORS errors, ensure:
1. Backend CORS middleware is configured (already set in `app/main.py`)
2. Backend is running on the expected port

### API Connection Issues
1. Verify backend is running: `curl http://localhost:8000/health`
2. Check API URL in `src/api/client.js`
3. Check browser console for detailed error messages

### Build Issues
1. Clear node_modules and reinstall: `rm -rf node_modules && npm install`
2. Clear Vite cache: `rm -rf node_modules/.vite`

