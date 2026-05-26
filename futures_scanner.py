#!/usr/bin/env python3
"""
Binance Futures Scanner Bot - All Pairs
Scans every 5 minutes, minimal risk strategy
"""

import ccxt
import pandas as pd
import time
import requests
import os
from datetime import datetime

# Telegram Config (optional)
TG_BOT_TOKEN = os.getenv('TG_BOT_TOKEN', '')
TG_CHAT_ID = os.getenv('TG_CHAT_ID', '')

def send_telegram(msg):
    """Send notification to Telegram"""
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        return
    try:
        url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
        data = {'chat_id': TG_CHAT_ID, 'text': msg, 'parse_mode': 'HTML'}
        requests.post(url, data=data, timeout=10)
    except:
        pass

# API Config - SET VIA ENVIRONMENT VARIABLES
API_KEY = os.getenv('BINANCE_API_KEY', '')
API_SECRET = os.getenv('BINANCE_API_SECRET', '')

# Trading Config
LEVERAGE = int(os.getenv('LEVERAGE', '10'))
RISK_PERCENT = int(os.getenv('RISK_PERCENT', '30'))  # Use 30% of balance per trade
TIMEFRAME = os.getenv('TIMEFRAME', '15m')
SCAN_INTERVAL = int(os.getenv('SCAN_INTERVAL', '300'))  # 5 minutes

# Exclude these
EXCLUDE = ['BTC/USDT', 'ETH/USDT', 'BTCUSDT', 'ETHUSDT']

# Strategy Config - RELAXED for more entries
RSI_PERIOD = 14
RSI_OVERSOLD = 35  # Relaxed threshold
RSI_OVERBOUGHT = 65
EMA_FAST = 9
EMA_SLOW = 21

# Risk Management - TIGHT stops
STOP_LOSS_PERCENT = float(os.getenv('STOP_LOSS_PERCENT', '1.0'))  # 1% SL (tight)
TAKE_PROFIT_PERCENT = float(os.getenv('TAKE_PROFIT_PERCENT', '2.0'))  # 2% TP (1:2 RR)

def calculate_rsi(df, period=14):
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def calculate_ema(df, period):
    return df['close'].ewm(span=period, adjust=False).mean()

def get_signal(exchange, symbol, timeframe):
    """Analyze market and return signal strength"""
    try:
        ohlcv = exchange.fetch_ohlcv(symbol, timeframe, limit=50)
        if len(ohlcv) < 30:
            return None, 0, 0
            
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        
        df['rsi'] = calculate_rsi(df, RSI_PERIOD)
        df['ema_fast'] = calculate_ema(df, EMA_FAST)
        df['ema_slow'] = calculate_ema(df, EMA_SLOW)
        
        latest = df.iloc[-1]
        prev = df.iloc[-2]
        
        rsi = latest['rsi']
        ema_fast = latest['ema_fast']
        ema_slow = latest['ema_slow']
        price = latest['close']
        
        # Calculate signal strength (0-100)
        strength = 0
        signal = None
        
        # LONG conditions
        if rsi < RSI_OVERSOLD:
            strength += 40
            if ema_fast > ema_slow:
                strength += 30
                signal = 'long'
            if prev['rsi'] < rsi:  # RSI turning up
                strength += 20
            if latest['close'] > latest['open']:  # Green candle
                strength += 10
                
        # SHORT conditions
        elif rsi > RSI_OVERBOUGHT:
            strength += 40
            if ema_fast < ema_slow:
                strength += 30
                signal = 'short'
            if prev['rsi'] > rsi:  # RSI turning down
                strength += 20
            if latest['close'] < latest['open']:  # Red candle
                strength += 10
        
        return signal, strength, price
        
    except Exception as e:
        return None, 0, 0

def get_all_futures_symbols(exchange):
    """Get all USDT futures pairs except BTC/ETH"""
    exchange.load_markets()
    symbols = []
    for symbol in exchange.symbols:
        if '/USDT' in symbol and ':USDT' in symbol:
            base = symbol.split('/')[0]
            if base not in ['BTC', 'ETH', '1000PEPE', '1000SHIB', '1000FLOKI', '1000LUNC']:
                symbols.append(symbol)
    return symbols

def execute_trade(exchange, symbol, side, balance, price):
    """Execute trade with minimal risk"""
    try:
        # Set leverage
        market_symbol = symbol.replace(':USDT', '')
        exchange.set_leverage(LEVERAGE, market_symbol)
        
        # Calculate position size (minimal)
        usdt_amount = balance * (RISK_PERCENT / 100)
        quantity = (usdt_amount * LEVERAGE) / price
        
        # Get market info for precision
        market = exchange.market(symbol)
        quantity = exchange.amount_to_precision(symbol, quantity)
        quantity = float(quantity)
        
        if quantity <= 0:
            print(f"    [!] Quantity too small for {symbol}")
            return None
        
        # Calculate SL/TP
        if side == 'long':
            sl_price = price * (1 - STOP_LOSS_PERCENT / 100)
            tp_price = price * (1 + TAKE_PROFIT_PERCENT / 100)
        else:
            sl_price = price * (1 + STOP_LOSS_PERCENT / 100)
            tp_price = price * (1 - TAKE_PROFIT_PERCENT / 100)
        
        sl_price = exchange.price_to_precision(symbol, sl_price)
        tp_price = exchange.price_to_precision(symbol, tp_price)
        
        print(f"\n{'='*50}")
        print(f"🚀 EXECUTING {side.upper()} on {symbol}")
        print(f"    Entry: ${price}")
        print(f"    Size: {quantity} ({usdt_amount:.2f} USDT x {LEVERAGE}x)")
        print(f"    SL: ${sl_price} (-{STOP_LOSS_PERCENT}%)")
        print(f"    TP: ${tp_price} (+{TAKE_PROFIT_PERCENT}%)")
        print(f"{'='*50}")
        
        # Place market order
        order_side = 'buy' if side == 'long' else 'sell'
        order = exchange.create_market_order(symbol, order_side, quantity)
        print(f"[+] Order filled! ID: {order['id']}")
        
        # Place SL
        sl_side = 'sell' if side == 'long' else 'buy'
        sl_order = exchange.create_order(
            symbol, 'stop_market', sl_side, quantity,
            params={'stopPrice': float(sl_price), 'reduceOnly': True}
        )
        print(f"[+] SL set! ID: {sl_order['id']}")
        
        # Place TP
        tp_order = exchange.create_order(
            symbol, 'take_profit_market', sl_side, quantity,
            params={'stopPrice': float(tp_price), 'reduceOnly': True}
        )
        print(f"[+] TP set! ID: {tp_order['id']}")
        
        # Send Telegram notification
        msg = f"""🚀 <b>TRADE EXECUTED</b>

<b>Pair:</b> {symbol}
<b>Side:</b> {side.upper()}
<b>Entry:</b> ${price}
<b>Size:</b> {quantity} ({usdt_amount:.2f} USDT x {LEVERAGE}x)
<b>SL:</b> ${sl_price} (-{STOP_LOSS_PERCENT}%)
<b>TP:</b> ${tp_price} (+{TAKE_PROFIT_PERCENT}%)

⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"""
        send_telegram(msg)
        
        return order
        
    except Exception as e:
        print(f"    [!] Trade error: {e}")
        return None

def check_open_positions(exchange):
    """Check if there are any open positions"""
    positions = exchange.fetch_positions()
    open_pos = [p for p in positions if float(p['contracts']) > 0]
    return open_pos

def main():
    if not API_KEY or not API_SECRET:
        print("[!] ERROR: BINANCE_API_KEY and BINANCE_API_SECRET must be set!")
        print("[*] Export them:")
        print('    export BINANCE_API_KEY="your_api_key"')
        print('    export BINANCE_API_SECRET="your_api_secret"')
        exit(1)
    
    print("=" * 60)
    print("🤖 FUTURES SCANNER BOT - ALL PAIRS")
    print(f"   Leverage: {LEVERAGE}x | Risk: {RISK_PERCENT}%")
    print(f"   SL: {STOP_LOSS_PERCENT}% | TP: {TAKE_PROFIT_PERCENT}%")
    print(f"   Scan interval: {SCAN_INTERVAL//60} minutes")
    print("=" * 60)
    
    exchange = ccxt.binanceusdm({
        'apiKey': API_KEY,
        'secret': API_SECRET,
    })
    
    # Get all symbols
    print("\n[*] Loading futures markets...")
    symbols = get_all_futures_symbols(exchange)
    print(f"[+] Found {len(symbols)} pairs to scan (excluding BTC/ETH)")
    
    while True:
        try:
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            print(f"\n{'='*60}")
            print(f"[{now}] Starting scan...")
            
            # Check balance
            balance = exchange.fetch_balance()
            usdt_balance = balance['USDT']['free']
            print(f"[*] Available balance: ${usdt_balance:.2f} USDT")
            
            if usdt_balance < 1:
                print("[!] Balance too low. Waiting...")
                time.sleep(SCAN_INTERVAL)
                continue
            
            # Check open positions
            open_positions = check_open_positions(exchange)
            if open_positions:
                print(f"[*] Open positions: {len(open_positions)}")
                for pos in open_positions:
                    pnl = float(pos['unrealizedPnl'])
                    print(f"    {pos['symbol']}: {pos['side']} | PnL: ${pnl:.4f}")
                print("[*] Waiting for positions to close...")
                time.sleep(SCAN_INTERVAL)
                continue
            
            # Scan all pairs
            best_signal = None
            best_strength = 0
            best_price = 0
            best_symbol = None
            
            print(f"[*] Scanning {len(symbols)} pairs...")
            
            for i, symbol in enumerate(symbols):
                signal, strength, price = get_signal(exchange, symbol, TIMEFRAME)
                
                if signal and strength > best_strength and strength >= 50:
                    best_signal = signal
                    best_strength = strength
                    best_price = price
                    best_symbol = symbol
                
                # Progress indicator
                if (i + 1) % 50 == 0:
                    print(f"    Scanned {i+1}/{len(symbols)}...")
                
                time.sleep(0.1)  # Rate limit
            
            # Execute best signal
            if best_signal and best_strength >= 50:
                print(f"\n🎯 BEST SIGNAL: {best_symbol}")
                print(f"    Direction: {best_signal.upper()}")
                print(f"    Strength: {best_strength}/100")
                execute_trade(exchange, best_symbol, best_signal, usdt_balance, best_price)
            else:
                print(f"\n[*] No strong signals found (need 50+ strength)")
                print(f"    Best was: {best_symbol} with {best_strength}/100")
            
            print(f"\n[*] Next scan in {SCAN_INTERVAL//60} minutes...")
            time.sleep(SCAN_INTERVAL)
            
        except KeyboardInterrupt:
            print("\n[!] Bot stopped by user")
            break
        except Exception as e:
            print(f"\n[!] Error: {e}")
            print("[*] Retrying in 60 seconds...")
            time.sleep(60)

if __name__ == '__main__':
    main()
