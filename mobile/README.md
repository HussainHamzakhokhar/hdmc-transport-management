# HDMC Mobile App

Flutter client for **Hussain Digital Material Carriage Company (HDMC)** — connects to the FastAPI backend with role-based navigation, trip lifecycle management, master data, financial modules, payments, reports, and search.

## Prerequisites

- [Flutter SDK](https://docs.flutter.dev/get-started/install) 3.3+ (Dart 3.3+)
- HDMC backend running (default `http://localhost:8000`)
- Demo data seeded: `python -m app.seed.demo_data` from `HDMC/backend`

## First-time setup

```bash
cd HDMC/mobile

# Generate android/ ios/ web/ platform folders (required — not committed yet)
flutter create .

# Install dependencies
flutter pub get

# Configure API URL — copy and edit if needed
cp .env.example .env
```

### API URL by device

| Environment | `API_BASE_URL` in `.env` |
|-------------|--------------------------|
| Android emulator | `http://10.0.2.2:8000` |
| iOS simulator | `http://localhost:8000` |
| Physical device | Your PC LAN IP, e.g. `http://192.168.1.10:8000` |

The Android emulator uses `10.0.2.2` to reach the host machine's `localhost`.

## Demo login credentials

After running backend seed (`python -m app.seed.demo_data`):

| Role | Email | Password |
|------|-------|----------|
| Super Admin | `admin@hdmc.pk` | `Admin@1234` |
| Adda Manager | `manager1@hdmc.pk` | `Test@1234` |
| Adda Manager | `manager2@hdmc.pk` | `Test@1234` |
| Contractor | `contractor1@hdmc.pk` | `Test@1234` |
| Dumper Owner | `owner1@hdmc.pk` | `Test@1234` |

## Run

```bash
# Start backend first (from HDMC/backend)
# uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

flutter run
```

## Analyze

```bash
flutter analyze
flutter test
```

## Project structure

```
lib/
├── main.dart                 # ProviderScope, dotenv, MaterialApp.router
├── router/app_router.dart    # go_router routes + auth redirect
├── providers/providers.dart  # authProvider, apiServiceProvider
├── core/                     # config, theme, enums, formatters
├── models/models.dart        # API DTOs
├── services/                 # ApiService (Dio + cookies), AuthService
├── widgets/                  # PaginatedListView, StatCard, forms, etc.
└── screens/                  # Feature screens by domain
```

## Role-based navigation

Bottom nav and drawer items are filtered per role (`lib/core/constants/navigation.dart`):

- **Super Admin** — Dashboard, Trips, Master Data, Reports + drawer (measurements, royalty, fuel, payments, users, settings, search)
- **Adda Manager** — Dashboard, Trips, Measurements, Dumpers
- **Contractor** — Dashboard, Trips, Contracts, Payments
- **Dumper Owner** — Dashboard, Trips, Payments

## Design

- Primary: `#0B2545`
- Accent: `#F2A93B`
- PKR formatting via `lib/core/utils/formatters.dart`

## Known gaps / follow-ups

- **Platform folders**: Run `flutter create .` before first build (not generated in this repo without Flutter CLI).
- **Document upload** on trip detail: view/download only; upload requires `file_picker` integration.
- **Offline mode**: Not implemented; requires network for all API calls.
- **User edit/deactivate**: Users screen supports create; edit existing users not yet in UI.
- **Deep linking**: Basic go_router paths only; no universal links configured.
