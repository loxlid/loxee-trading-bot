# Loxee Trading Bot

Binance Futures Scanner Bot - Auto trading dengan RSI + EMA strategy.

## Installation

```bash
git clone https://github.com/loxlid/loxee-trading-bot.git
cd loxee-trading-bot
pip install -r requirements.txt
```

## Features

- 🔍 Scan 600+ futures pairs (exclude BTC/ETH)
- 📊 RSI + EMA crossover strategy
- 🎯 Auto entry dengan SL/TP
- 📱 Telegram notification
- ⚡ Scan setiap 5 menit

## Requirements

```bash
pip install ccxt pandas requests
```

## Setup

### 1. Buat API Key Binance

1. Buka https://www.binance.com/en/my/settings/api-management
2. Klik **Create API** → pilih **System generated**
3. Enable permissions:
   - ✅ Enable Reading
   - ✅ Enable Spot & Margin Trading
   - ✅ Enable Futures
4. Copy API Key dan Secret Key

### 2. Set Environment Variables

```bash
# Required
export BINANCE_API_KEY="your_api_key"
export BINANCE_API_SECRET="your_api_secret"

# Optional - Telegram notifications
export TG_BOT_TOKEN="your_telegram_bot_token"
export TG_CHAT_ID="your_chat_id"
```

### 3. (Optional) Custom Settings

```bash
export LEVERAGE="10"           # Default: 10
export RISK_PERCENT="30"       # Default: 30 (% balance per trade)
export STOP_LOSS_PERCENT="1.0" # Default: 1.0%
export TAKE_PROFIT_PERCENT="2.0" # Default: 2.0%
export TIMEFRAME="15m"         # Default: 15m
export SCAN_INTERVAL="300"     # Default: 300 (5 minutes)
```

## Run

```bash
python futures_scanner.py
```

### Run 24/7 dengan screen

```bash
screen -S trading-bot
python futures_scanner.py
# Tekan Ctrl+A lalu D untuk detach
```

### Run 24/7 dengan pm2

```bash
pm2 start futures_scanner.py --name trading-bot --interpreter python3
pm2 save
```

## Strategy

### Entry Conditions

**LONG:**
- RSI < 35 (oversold)
- EMA9 > EMA21 (uptrend)
- RSI turning up
- Green candle confirmation

**SHORT:**
- RSI > 65 (overbought)
- EMA9 < EMA21 (downtrend)
- RSI turning down
- Red candle confirmation

### Risk Management

- Stop Loss: 1% (tight)
- Take Profit: 2% (1:2 risk/reward)
- Max 1 position at a time
- Signal strength minimum 50/100

## Telegram Setup (Optional)

1. Chat @BotFather di Telegram
2. Kirim `/newbot` dan ikuti instruksi
3. Copy bot token
4. Kirim pesan ke bot lu
5. Buka `https://api.telegram.org/bot<TOKEN>/getUpdates`
6. Cari `chat.id` — itu Chat ID lu

## Disclaimer

⚠️ **USE AT YOUR OWN RISK**

- Trading futures sangat berisiko
- Bisa kehilangan seluruh modal
- Bot ini bukan financial advice
- Selalu test dengan modal kecil dulu

## License

MIT
