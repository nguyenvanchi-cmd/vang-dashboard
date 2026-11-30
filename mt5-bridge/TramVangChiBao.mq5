//+------------------------------------------------------------------+
//| TramVangChiBao.mq5                                               |
//| Đọc giá trị chỉ báo trên biểu đồ đang gắn và ghi ra tệp           |
//| MQL5\Files\tramvang_ind.json để cầu nối Trạm Vàng gửi lên trang.  |
//| EA này KHÔNG đặt, sửa hay đóng lệnh.                              |
//+------------------------------------------------------------------+
#property copyright "Trạm Vàng"
#property version   "1.00"
#property description "Ghi giá trị chỉ báo ra tệp cho cầu nối Trạm Vàng. Không giao dịch."

// Mỗi chỉ báo viết dạng  tên|bộ_đệm,bộ_đệm  và cách nhau bằng dấu ;
// tên = đường dẫn trong thư mục MQL5\Indicators, không cần đuôi .ex5
// Ví dụ: Examples\RSI|0;Examples\MACD|0,1;TenChiBaoCuaAnh|0,1
input string InpIndicators = "Examples\\RSI|0";  // Danh sách chỉ báo
input int    InpSeconds    = 2;                  // Ghi tệp mỗi bao nhiêu giây
input int    InpLookback   = 100;                // Tìm mũi tên/tín hiệu gần nhất trong bao nhiêu nến

string g_names[];
string g_bufs[];
int    g_handles[];

//+------------------------------------------------------------------+
int OnInit()
  {
   string parts[];
   int n = StringSplit(InpIndicators, ';', parts);
   ArrayResize(g_names, 0);
   ArrayResize(g_bufs, 0);
   ArrayResize(g_handles, 0);
   for(int i = 0; i < n; i++)
     {
      string p = parts[i];
      StringTrimLeft(p);
      StringTrimRight(p);
      if(p == "")
         continue;
      string kv[];
      int m = StringSplit(p, '|', kv);
      string nm = kv[0];
      StringTrimLeft(nm);
      StringTrimRight(nm);
      string bl = (m > 1) ? kv[1] : "0";
      int h = iCustom(_Symbol, _Period, nm);
      if(h == INVALID_HANDLE)
         PrintFormat("Trạm Vàng: không mở được chỉ báo '%s' (lỗi %d)", nm, GetLastError());
      int k = ArraySize(g_names);
      ArrayResize(g_names, k + 1);
      ArrayResize(g_bufs, k + 1);
      ArrayResize(g_handles, k + 1);
      g_names[k] = nm;
      g_bufs[k] = bl;
      g_handles[k] = h;
     }
   EventSetTimer(MathMax(1, InpSeconds));
   WriteFile();
   return(INIT_SUCCEEDED);
  }

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
  {
   EventKillTimer();
   for(int i = 0; i < ArraySize(g_handles); i++)
      if(g_handles[i] != INVALID_HANDLE)
         IndicatorRelease(g_handles[i]);
  }

void OnTick() {}
void OnTimer() { WriteFile(); }

//+------------------------------------------------------------------+
bool IsVal(double v)
  {
   return(v != EMPTY_VALUE && MathIsValidNumber(v));
  }

string Num(double v)
  {
   if(!IsVal(v))
      return("null");
   return(DoubleToString(v, 6));
  }

string Esc(string s)
  {
   StringReplace(s, "\\", "\\\\");
   StringReplace(s, "\"", "\\\"");
   return(s);
  }

//+------------------------------------------------------------------+
void WriteFile()
  {
   string tf = EnumToString(_Period);
   StringReplace(tf, "PERIOD_", "");
   string js = "{\"t\":" + IntegerToString((long)TimeGMT()) +
               ",\"symbol\":\"" + Esc(_Symbol) + "\",\"tf\":\"" + tf + "\",\"items\":[";
   for(int i = 0; i < ArraySize(g_names); i++)
     {
      if(i > 0)
         js += ",";
      js += "{\"name\":\"" + Esc(g_names[i]) + "\",\"ok\":" + (g_handles[i] != INVALID_HANDLE ? "true" : "false") + ",\"buffers\":[";
      string b[];
      int k = StringSplit(g_bufs[i], ',', b);
      for(int j = 0; j < k; j++)
        {
         int bi = (int)StringToInteger(b[j]);
         double arr[];
         ArraySetAsSeries(arr, true);
         int got = (g_handles[i] == INVALID_HANDLE) ? 0 : CopyBuffer(g_handles[i], bi, 0, MathMax(2, InpLookback), arr);
         double cur = (got > 0) ? arr[0] : EMPTY_VALUE;
         double prev = (got > 1) ? arr[1] : EMPTY_VALUE;
         // giá trị gần nhất khác rỗng/0: dùng cho chỉ báo vẽ mũi tên (chỉ có giá trị ở nến có tín hiệu)
         double last = EMPTY_VALUE;
         int ago = -1;
         for(int s = 0; s < got; s++)
            if(IsVal(arr[s]) && arr[s] != 0.0)
              {
               last = arr[s];
               ago = s;
               break;
              }
         if(j > 0)
            js += ",";
         js += "{\"i\":" + IntegerToString(bi) + ",\"cur\":" + Num(cur) + ",\"prev\":" + Num(prev) +
               ",\"last\":" + Num(last) + ",\"ago\":" + (ago >= 0 ? IntegerToString(ago) : "null") + "}";
        }
      js += "]}";
     }
   js += "]}";
   // ghi tệp tạm rồi đổi tên để cầu nối không đọc phải tệp đang ghi dở
   int fh = FileOpen("tramvang_ind.tmp", FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_SHARE_READ, '\t', CP_UTF8);
   if(fh == INVALID_HANDLE)
      return;
   FileWriteString(fh, js);
   FileClose(fh);
   FileMove("tramvang_ind.tmp", 0, "tramvang_ind.json", FILE_REWRITE);
  }
//+------------------------------------------------------------------+
