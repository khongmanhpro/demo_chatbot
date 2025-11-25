# 📚 Documentation Index

Welcome to the Yuxi-Know documentation! This directory contains all project documentation organized by topic.

---

## 📖 Quick Start Guides

### For Backend Teams
- **[Token Generation Guide](./guides/TOKEN_GENERATION.md)** - How to create and use API tokens for agents

### For Developers
- **[API Authentication](./api/API_AUTHENTICATION.md)** - Complete API authentication reference

---

## 📁 Documentation Structure

```
docs/
├── README.md                    # This file - Documentation index
├── guides/                      # User guides
│   └── TOKEN_GENERATION.md     # Token creation and usage
├── api/                         # API documentation
│   └── API_AUTHENTICATION.md   # Authentication reference
└── development/                 # Developer documentation
    ├── AGENTS.md               # Agent architecture
    ├── CLAUDE.md               # AI assistant rules
    └── CONFIG_SUMMARY.md       # Configuration reference
```

---

## 🎯 Common Tasks

### I want to...

**Generate a token for my backend**
→ Read [Token Generation Guide](./guides/TOKEN_GENERATION.md)

**Understand the API**
→ Read [API Authentication](./api/API_AUTHENTICATION.md)

**Learn about agent architecture**
→ Read [AGENTS.md](./development/AGENTS.md)

**Configure the system**
→ Read [CONFIG_SUMMARY.md](./development/CONFIG_SUMMARY.md)

---

## 🔧 Development

### Agent Development
- [AGENTS.md](./development/AGENTS.md) - Agent architecture and design
- [CLAUDE.md](./development/CLAUDE.md) - AI coding assistant rules

### Configuration
- [CONFIG_SUMMARY.md](./development/CONFIG_SUMMARY.md) - System configuration reference

---

## 🌐 API Reference

### Authentication
- [API_AUTHENTICATION.md](./api/API_AUTHENTICATION.md) - Token-based authentication

### Endpoints
See the main [API Documentation](./api/API_AUTHENTICATION.md#api-usage) for available endpoints.

---

## 📝 Project Info

- **Project**: Yuxi-Know Multi-Agent Chatbot Platform
- **Main Features**: Insurance Advisor Agent, Knowledge Base RAG, Graph Database
- **Tech Stack**: Python, FastAPI, LangChain, LangGraph, Vue.js

---

## 🤝 Contributing

When adding new documentation:
1. Place user guides in `guides/`
2. Place API docs in `api/`
3. Place dev docs in `development/`
4. Update this README index

---

## 📞 Support

For issues or questions:
- Check existing documentation first
- Review logs in `saves/logs/`
- Check Docker container status: `docker ps`
