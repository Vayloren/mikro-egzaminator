import streamlit as st
import google.generativeai as genai
import json
import PyPDF2

# --- INICJALIZACJA PAMIĘCI (SESSION STATE) ---
# To sprawia, że pytania nie znikną, gdy będziesz klikać odpowiedzi!
if 'dane_quizu' not in st.session_state:
    st.session_state['dane_quizu'] = None

# --- FUNKCJA POMOCNICZA DO CZYTANIA PLIKÓW ---
def wyciagnij_tekst_z_pliku(plik):
    tekst = ""
    if plik.name.endswith('.pdf'):
        czytnik = PyPDF2.PdfReader(plik)
        for strona in czytnik.pages:
            tekst += strona.extract_text() + "\n"
    elif plik.name.endswith('.txt'):
        tekst = plik.read().decode('utf-8')
    return tekst

# 1. Konfiguracja AI (TUTAJ WKLEJ SWÓJ KLUCZ)
MOJ_KLUCZ_API = st.secrets["GEMINI_API_KEY"]
genai.configure(api_key=MOJ_KLUCZ_API)

# Wybieramy model 2.5 Flash, który u Ciebie zadziałał
model = genai.GenerativeModel('gemini-2.5-flash')

st.title("🎓 Mikro-Egzaminator: Interaktywny Test")
st.write("Wgraj PDFy, wygeneruj pytania i rozwiąż kolokwium bezpośrednio na stronie!")

st.subheader("Krok 1: Wgraj materiały")

plik_notatki = st.file_uploader("📚 Wgraj notatki / podręcznik (PDF, TXT)", type=['pdf', 'txt'])
plik_pytania = st.file_uploader("📝 Wgraj stare pytania / giełdę (PDF, TXT)", type=['pdf', 'txt'])

# ZMIANA: Suwak pozwala teraz wygenerować aż do 40 pytań!
liczba_pytan = st.slider("Ile pytań chcesz wygenerować?", min_value=1, max_value=40, value=5)

# --- PRZYCISK GENEROWANIA ---
if st.button("Generuj Test"):
    if plik_notatki and plik_pytania:
        with st.spinner('Czytam pliki i układam pytania... to może potrwać dłuższą chwilę przy dużej ilości pytań!'):
            tekst_notatek = wyciagnij_tekst_z_pliku(plik_notatki)
            tekst_pytan = wyciagnij_tekst_z_pliku(plik_pytania)
            
            prompt = f"""
            Jesteś bezlitosnym, ale sprawiedliwym profesorem mikrobiologii. 
            Twoim zadaniem jest ułożenie {liczba_pytan} pytań testowych (wielokrotnego wyboru A, B, C, D, E).
            
            ZASADA 1 - BAZA WIEDZY: Pytania i poprawne odpowiedzi muszą opierać się WYŁĄCZNIE na tym tekście:
            {tekst_notatek}
            
            ZASADA 2 - STYL: Wzoruj się na trudności i formacie poniższych starych pytań:
            {tekst_pytan}
            
            ZASADA 3 - FORMAT: Zwróć wynik WYŁĄCZNIE jako poprawny obiekt JSON. Schemat:
            [
              {{
                "pytanie": "Treść pytania...",
                "A": "...",
                "B": "...",
                "C": "...",
                "D": "...",
                "E": "...",
                "poprawna": "A",
                "wyjasnienie": "Krótkie wyjaśnienie."
              }}
            ]
            """
            
            try:
                odpowiedz = model.generate_content(prompt)
                oczyszczony_tekst = odpowiedz.text.replace("```json", "").replace("```", "").strip()
                lista_pytan = json.loads(oczyszczony_tekst)
                
                # ZAPISUJEMY WYNIK DO PAMIĘCI!
                st.session_state['dane_quizu'] = lista_pytan
                st.success("Test wygenerowany pomyślnie! Zjedź w dół, aby go rozwiązać.")
                
            except Exception as e:
                st.error("Ups! Wystąpił błąd podczas generowania.")
                st.write(f"Szczegóły błędu: {e}")
    else:
        st.warning("Musisz wgrać oba pliki!")


# --- KROK 2: INTERAKTYWNY FORMULARZ TESTU ---
# Jeśli w pamięci są jakieś wygenerowane pytania, to je wyświetlamy
if st.session_state['dane_quizu']:
    st.divider()
    st.subheader("📝 Twój Test")
    
    # Używamy st.form, aby zebrać odpowiedzi przed kliknięciem "Sprawdź"
    with st.form("formularz_testu"):
        odpowiedzi_uzytkownika = {}
        
        # Pętla rysująca pytania z klikalnymi kółeczkami
        for i, p in enumerate(st.session_state['dane_quizu']):
            pytanie_tekst = p.get('pytanie', p.get('Pytanie', 'Brak treści pytania'))
            st.markdown(f"#### Pytanie {i+1}: {pytanie_tekst}")
            
            # Bezpieczne pobieranie opcji (w razie gdyby AI użyło małych liter)
            opcja_a = p.get('A', p.get('a', '...'))
            opcja_b = p.get('B', p.get('b', '...'))
            opcja_c = p.get('C', p.get('c', '...'))
            opcja_d = p.get('D', p.get('d', '...'))
            opcja_e = p.get('E', p.get('e', '...'))

            # Tworzymy listę opcji do wyboru
            opcje = [
                f"A. {opcja_a}",
                f"B. {opcja_b}",
                f"C. {opcja_c}",
                f"D. {opcja_d}",
                f"E. {opcja_e}"
            ]
            
            # Rysujemy klikalne opcje (radio buttons)
            wybor = st.radio("Zaznacz odpowiedź:", opcje, key=f"pyt_{i}", index=None)
            odpowiedzi_uzytkownika[i] = wybor # Zapisujemy, co kliknął użytkownik
            
            st.write("---")
            
        # Tego przycisku brakowało! Musi być wewnątrz 'with st.form'
        przycisk_sprawdz = st.form_submit_button("Zakończ test i sprawdź mój wynik!")

    # --- KROK 3: SPRAWDZANIE WYNIKÓW ---
    if przycisk_sprawdz:
        st.subheader("📊 Twoje Wyniki")
        zdobyte_punkty = 0
        
        # Przechodzimy przez pytania jeszcze raz i oceniamy
        for i, p in enumerate(st.session_state['dane_quizu']):
            
            # BEZPIECZNE POBIERANIE DANYCH
            poprawna_litera = p.get('poprawna', p.get('Poprawna', p.get('odpowiedz', 'A')))
            wyjasnienie = p.get('wyjasnienie', p.get('Wyjasnienie', 'Brak wyjaśnienia w wygenerowanych danych.'))
            pytanie_tekst = p.get('pytanie', p.get('Pytanie', 'Brak treści pytania'))
            
            wybor_uzytkownika = odpowiedzi_uzytkownika[i] 
            
            st.markdown(f"**Pytanie {i+1}:** {pytanie_tekst}")
            
            if wybor_uzytkownika:
                # Wyciągamy pierwszą literę z wyboru użytkownika
                wybrana_litera = wybor_uzytkownika[0] 
                
                # Upewniamy się, że wielkość liter nie ma znaczenia
                if wybrana_litera.upper() == poprawna_litera.upper():
                    st.success(f"✅ Dobrze! Twój wybór: {wybor_uzytkownika}")
                    zdobyte_punkty += 1
                else:
                    st.error(f"❌ Źle. Twój wybór: {wybor_uzytkownika}")
                    st.info(f"Poprawna odpowiedź to: **{poprawna_litera}**")
            else:
                st.warning("⚠️ Nie zaznaczono żadnej odpowiedzi.")
                st.info(f"Poprawna odpowiedź to: **{poprawna_litera}**")
                
            # Na koniec zawsze pokazujemy wyjaśnienie
            st.caption(f"💡 **Wyjaśnienie:** {wyjasnienie}")
            st.write("---")
            
        # Wielkie podsumowanie wyniku na samym dole
        st.metric(label="Ostateczny wynik", value=f"{zdobyte_punkty} / {len(st.session_state['dane_quizu'])}")
        
        if zdobyte_punkty == len(st.session_state['dane_quizu']):
            st.balloons() # Wypuszcza animację balonów przy maksymalnym wyniku!