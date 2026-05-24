import asyncio
import os
import ccxt.async_support as ccxt
from telegram import Bot
from dotenv import load_dotenv

# Load env untuk pengujian di komputer lokal
load_dotenv()

TELEGRAM_TOKEN = os.getenv('TELEGRAM_TOKEN')
CHAT_ID = os.getenv('CHAT_ID')

SYMBOLS = ['BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'BNB/USDT', 'XRP/USDT', 
           'ADA/USDT', 'DOGE/USDT', 'AVAX/USDT', 'DOT/USDT', 'LINK/USDT',
           'TRX/USDT', 'MATIC/USDT', 'UNI/USDT', 'ATOM/USDT', 'ETC/USDT',
           'LTC/USDT', 'NEAR/USDT', 'APT/USDT', 'SAND/USDT', 'MANA/USDT',
           'FIL/USDT', 'ARB/USDT', 'OP/USDT', 'PEPE/USDT', 'SHIB/USDT']

swept_status = {symbol: False for symbol in SYMBOLS}

async def send_msg(msg):
    if not TELEGRAM_TOKEN or not CHAT_ID:
        print("⚠️ PERINGATAN: TELEGRAM_TOKEN atau CHAT_ID belum dikonfigurasi di GitHub Secrets!")
        return
    try:
        async with Bot(token=TELEGRAM_TOKEN) as tg_bot:
            await tg_bot.send_message(chat_id=CHAT_ID, text=msg, parse_mode='Markdown')
    except Exception as e:
        print(f"Gagal kirim Telegram: {e}")

async def check_setup(symbol, exchange):
    try:
        # Menggunakan TF H1 dan M5 untuk percepatan testing frekuensi setup
        h1 = await exchange.fetch_ohlcv(symbol, '1h', limit=2)
        m5 = await exchange.fetch_ohlcv(symbol, '5m', limit=5)
        
        if len(h1) < 2 or len(m5) < 2:
            return

        h1_high, h1_low = h1[0][2], h1[0][3]
        current_price = h1[1][4]
        
        # 1. Logika Deteksi Instan Sweeping Area POI H1
        is_swept = current_price > h1_high or current_price < h1_low
        
        if is_swept and not swept_status[symbol]:
            last, prev = m5[-1], m5[-2]
            
            # 2. Logika Entry Model #1 (Engulfing Konfirmasi M5)
            bullish = last[4] > prev[1] and last[4] > last[1]
            bearish = last[4] < prev[1] and last[4] < last[1]
            
            if bullish or bearish:
                body = abs(last[4] - last[1])
                wick = (last[2] - max(last[4], last[1])) if bullish else (min(last[4], last[1]) - last[3])
                
                # 3. Logika Pembagian Batasan Entry CRT: Body vs Wick
                if body > wiki:
                    entry = last[4] # Limit di Body
                    reason_limit = "BODY lebih tebal dari wick, order limit dipasang pada harga CLOSE M5."
                else:
                    entry = last[2] if bullish else last[3] # Limit di ujung Wick
                    reason_limit = "WICK lebih panjang dari body, order limit dipasang pada UJUNG WICK M5."
                
                sl = last[3] if bullish else last[2]
                risk = abs(entry - sl)
                if risk == 0: return
                
                tp = entry + (risk * 2) if bullish else entry - (risk * 2)
                tipe_setup = "🟢 BUY / LONG" if bullish else "🔴 SELL / SHORT"
                
                msg = (f"🚨 *CRT AUTOMATIC ALERT ({tipe_setup})*\n"
                       f"━━━━━━━━━━━━━━━━━━\n"
                       f"💎 *Pair:* `{symbol}`\n"
                       f"🎯 *Harga Entry:* `{entry:.5f}`\n"
                       f"❌ *Stop Loss (SL):* `{sl:.5f}`\n"
                       f"✅ *Take Profit (TP):* `{tp:.5f}`\n"
                       f"⚖️ *Risk/Reward:* `Minimal 1:2`\n"
                       f"━━━━━━━━━━━━━━━━━━\n"
                       f"🔍 *DETAIL ALASAN SETUP (CRT):*\n"
                       f"• *H1 POI Swept:* Harga berjalan (`{current_price:.5f}`) berhasil menyapu (*swept*) area likuiditas H1 sebelumnya (`{h1_high:.5f}` / `{h1_low:.5f}`).\n"
                       f"• *M5 Confirmation:* Teridentifikasi candle Engulfing pada TF M5 (*Entry Model #1*).\n"
                       f"• *Eksekusi:* {reason_limit}")
                
                await send_msg(msg)
                swept_status[symbol] = True
                
        if not (current_price > h1_high or current_price < h1_low):
            swept_status[symbol] = False
            
    except Exception as e:
        print(f"Koneksi/Data error pada pair {symbol}: {e}")

async def main():
    exchange = ccxt.binance({'enableRateLimit': True})
    print("🚀 Bot CRT H1/M5 memulai pemindaian jangka pendek...")
    
    # KUNCI UTAMA: Kita lakukan 3 siklus scanning lalu biarkan script selesai (berhenti rapi)
    # Jadwal rutin pengecekan berikutnya diserahkan sepenuhnya ke sistem cron '*/5 * * * *' di main.yml
    for i in range(3):
        print(f"Siklus pemindaian ke-{i+1} dari 3...")
        tasks = [check_setup(s, exchange) for s in SYMBOLS]
        await asyncio.gather(*tasks)
        if i < 2:  # Jangan sleep di siklus terakhir
            await asyncio.sleep(15)
        
    await exchange.close()
    print("✅ Sesi pemindaian selesai dengan sukses.")

if __name__ == "__main__":
    asyncio.run(main())