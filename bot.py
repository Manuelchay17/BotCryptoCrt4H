import asyncio
import os
import ccxt.async_support as ccxt
from telegram import Bot
from dotenv import load_dotenv

# Membaca file .env
load_dotenv()

# KONFIGURASI KREDENSIAL
TELEGRAM_TOKEN = os.getenv('TELEGRAM_TOKEN')
CHAT_ID = os.getenv('CHAT_ID')

# DAFTAR 25 COIN
SYMBOLS = ['BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'BNB/USDT', 'XRP/USDT', 
           'ADA/USDT', 'DOGE/USDT', 'AVAX/USDT', 'DOT/USDT', 'LINK/USDT',
           'TRX/USDT', 'MATIC/USDT', 'UNI/USDT', 'ATOM/USDT', 'ETC/USDT',
           'LTC/USDT', 'NEAR/USDT', 'APT/USDT', 'SAND/USDT', 'MANA/USDT',
           'FIL/USDT', 'ARB/USDT', 'OP/USDT', 'PEPE/USDT', 'SHIB/USDT']

bot = Bot(token=TELEGRAM_TOKEN)

# State untuk mengunci koin yang sudah swept agar tidak spam tiap menit
swept_status = {symbol: False for symbol in SYMBOLS}

async def send_msg(msg):
    try:
        await bot.send_message(chat_id=CHAT_ID, text=msg, parse_mode='Markdown')
    except Exception as e:
        print(f"Gagal kirim Telegram: {e}")

async def check_setup(symbol, exchange):
    try:
        # PENGGUNAAN H1 (ANCHOR) DAN M5 (ENTRY TRIGGER) UNTUK TES FREKUENSI
        h1 = await exchange.fetch_ohlcv(symbol, '1h', limit=2)
        m5 = await exchange.fetch_ohlcv(symbol, '5m', limit=5)
        
        if len(h1) < 2 or len(m5) < 2:
            return

        # h1[0] = candle H1 sebelumnya (yang sudah close), h1[1] = candle yang sedang berjalan
        h1_high, h1_low = h1[0][2], h1[0][3]
        current_price = h1[1][4]
        
        # 1. Logika Sweep Instan (Tanpa nunggu close H1)
        is_swept = current_price > h1_high or current_price < h1_low
        
        if is_swept and not swept_status[symbol]:
            last, prev = m5[-1], m5[-2]
            
            # 2. Logika Entry Model #1 (Engulfing M5)
            # Bullish Engulfing: Candle M5 hijau memakan candle M5 merah sebelumnya
            bullish = last[4] > prev[1] and last[4] > last[1]
            # Bearish Engulfing: Candle M5 merah memakan candle M5 hijau sebelumnya
            bearish = last[4] < prev[1] and last[4] < last[1]
            
            if bullish or bearish:
                body = abs(last[4] - last[1])
                # Menghitung panjang wick/shadow berdasarkan jenis candle
                wick = (last[2] - max(last[4], last[1])) if bullish else (min(last[4], last[1]) - last[3])
                
                # 3. Logika Batasan Entry CRT: Body vs Wick
                if body > wick:
                    entry = last[4] # Limit di Body (Harga Close M5)
                    reason = "Body M5 > Wick M5: Limit Order dipasang di area BODY (Harga Close)."
                else:
                    entry = last[2] if bullish else last[3] # Limit di Ujung Wick (High/Low)
                    reason = "Wick M5 > Body M5: Limit Order dipasang di area WICK (Ujung Shadow)."
                
                # Menentukan Stop Loss di ujung swing candle konfirmasi M5
                sl = last[3] if bullish else last[2]
                
                # Menghitung Take Profit minimal Risk-to-Reward 1:2
                risk = abs(entry - sl)
                tp = entry + (risk * 2) if bullish else entry - (risk * 2)
                
                # Format Pesan Alert Ke Telegram
                tipe_setup = "🟢 BUY/LONG" if bullish else "🔴 SELL/SHORT"
                msg = (f"🚨 *CRT SETUP DETECTED ({tipe_setup})*\n"
                       f"━━━━━━━━━━━━━━━━━━\n"
                       f"💎 *Pair:* `{symbol}`\n"
                       f"🎯 *Entry Limit:* `{entry:.5f}`\n"
                       f"❌ *Stop Loss:* `{sl:.5f}`\n"
                       f"✅ *Take Profit:* `{tp:.5f}`\n"
                       f"⚖️ *Risk/Reward:* `1:2`\n"
                       f"━━━━━━━━━━━━━━━━━━\n"
                       f"🔍 *Alasan Pengambilan Setup:*\n"
                       f"• Harga saat ini `{current_price:.5f}` sukses melakukan *Sweeping Liquidity* pada High/Low H1 sebelumnya (`{h1_high:.5f}`/`{h1_low:.5f}`).\n"
                       f"• Terjadi *Market Structure Shift* berupa Engulfing di TF M5.\n"
                       f"• Detail Eksekusi: {reason}")
                
                await send_msg(msg)
                swept_status[symbol] = True # Kunci agar koin ini tidak mengirim alert terus-menerus
        
        # Reset status kunci jika harga kembali masuk ke dalam range normal H1
        if not (current_price > h1_high or current_price < h1_low):
            swept_status[symbol] = False
            
    except Exception as e:
        pass # Mengabaikan error koneksi sementara dari exchange

async def main():
    # Mengaktifkan rate limit agar API Binance tidak memblokir IP Anda
    exchange = ccxt.binance({'enableRateLimit': True})
    print("🚀 Bot CRT H1/M5 sedang berjalan... Memantau 25 koin.")
    while True:
        await asyncio.gather(*(check_setup(s, exchange) for s in SYMBOLS))
        await asyncio.sleep(15) # Cek market setiap 15 detik untuk keakuratan TF M5

if __name__ == "__main__":
    asyncio.run(main())