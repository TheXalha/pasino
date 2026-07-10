import sys
import time
import subprocess
import logging

# Set up logging format
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

# ---------------------------------------------------------------------------
# DEPENDENCY CHECK & AUTO-INSTALLATION
# ---------------------------------------------------------------------------
def check_and_install_dependencies():
    required_packages = {
        "selenium": "selenium",
        "webdriver_manager": "webdriver-manager"
    }
    
    missing_packages = []
    for module_name, pip_name in required_packages.items():
        try:
            __import__(module_name)
        except ImportError:
            missing_packages.append(pip_name)
            
    if missing_packages:
        logging.info(f"Missing packages detected: {missing_packages}. Installing them now...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", *missing_packages])
            logging.info("Packages successfully installed!")
        except Exception as e:
            logging.error(f"Failed to install packages automatically: {e}")
            logging.error("Please run: pip install selenium webdriver-manager")
            sys.exit(1)

# Run dependency check before importing Selenium components
check_and_install_dependencies()

# Now safe to import selenium and webdriver_manager
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    NoSuchElementException, 
    TimeoutException, 
    StaleElementReferenceException
)
from webdriver_manager.chrome import ChromeDriverManager

# ---------------------------------------------------------------------------
# CONFIGURATION & PARAMETERS
# ---------------------------------------------------------------------------
TARGET_CRYPTO = "tron"        # Expected Cryptocurrency (case-insensitive check)
TARGET_BASE_BET = "0.00000100" # Expected Base Bet
TARGET_PAYOUT = "2.20009"      # Expected Payout
CHECK_INTERVAL_SECONDS = 5    # Time between checks

# Target URL (Adjust if necessary, or the user can navigate manually)
TARGET_URL = "https://pasino.com/" # Or whatever the actual URL is

# XPaths configuration (with multiple fallback options)
SELECTORS = {
    # 1. The cryptocurrency container or selection text
    "cryptocurrency": [
        "//*[contains(translate(text(), 'CRYPTOCURRENCY', 'cryptocurrency'), 'cryptocurrency')]/following-sibling::*[contains(@class, 'select') or contains(@class, 'dropdown')]//*[text()]",
        "//*[contains(translate(text(), 'CRYPTOCURRENCY', 'cryptocurrency'), 'cryptocurrency')]/..//*[contains(@class, 'select') or contains(@class, 'dropdown')]",
        "//div[contains(@class, 'crypto')]//*[text()]",
        "//*[text()='Cryptocurrency']/following::*[contains(@class, 'select') or contains(@class, 'dropdown')][1]",
        # Fallback to search all text elements containing 'Tron'
        "//*[self::div or self::span or self::button or self::p][translate(text(), 'TRON', 'tron')='tron']"
    ],
    
    # 2. Base Bet Input
    "base_bet": [
        "//input[@placeholder='Base Bet']",
        "//*[contains(text(), 'Base Bet')]/following::input[1]",
        "//label[contains(text(), 'Base Bet')]/..//input",
        "//input[preceding::*[contains(text(), 'Base Bet')]][1]"
    ],
    
    # 3. Payout Input
    "payout": [
        "//input[@placeholder='Payout']",
        "//*[contains(text(), 'Payout')]/following::input[1]",
        "//label[contains(text(), 'Payout')]/..//input",
        "//input[preceding::*[contains(text(), 'Payout')]][1]"
    ],
    
    # 4. Start Rolling / Action Button
    "start_rolling_btn": [
        "//button[contains(translate(text(), 'START ROLLING', 'start rolling'), 'start rolling')]",
        "//*[contains(translate(text(), 'START ROLLING', 'start rolling'), 'start rolling')]",
        "//button[contains(., 'START ROLLING')]",
        "//*[contains(@class, 'button') or contains(@class, 'btn')][contains(translate(., 'START ROLLING', 'start rolling'), 'start rolling')]"
    ]
}

# ---------------------------------------------------------------------------
# DEBBUGGING HELPER FUNCTIONS
# ---------------------------------------------------------------------------
def dump_page_elements(driver):
    """
    Scans the page and logs active inputs, buttons, and key texts.
    Very useful if selectors fail.
    """
    logging.info("--- HTML ELEMENT INSPECTOR MODE ---")
    
    # Print all inputs
    inputs = driver.find_elements(By.TAG_NAME, "input")
    logging.info(f"Found {len(inputs)} input fields:")
    for idx, inp in enumerate(inputs):
        try:
            placeholder = inp.get_attribute("placeholder") or "N/A"
            val = inp.get_attribute("value") or "N/A"
            name = inp.get_attribute("name") or "N/A"
            id_attr = inp.get_attribute("id") or "N/A"
            classes = inp.get_attribute("class") or "N/A"
            logging.info(f"  [{idx}] ID: {id_attr} | Name: {name} | Placeholder: {placeholder} | Value: {val} | Class: {classes}")
        except Exception:
            pass

    # Print all buttons
    buttons = driver.find_elements(By.TAG_NAME, "button")
    logging.info(f"Found {len(buttons)} buttons:")
    for idx, btn in enumerate(buttons):
        try:
            text = btn.text.strip().replace('\n', ' ')
            classes = btn.get_attribute("class") or "N/A"
            logging.info(f"  [{idx}] Text: '{text}' | Class: {classes}")
        except Exception:
            pass

    # Look for dropdowns or selects
    selects = driver.find_elements(By.XPATH, "//*[contains(@class, 'select') or contains(@class, 'dropdown') or self::select]")
    logging.info(f"Found {len(selects)} dropdown/select-like elements:")
    for idx, sel in enumerate(selects):
        try:
            text = sel.text.strip().replace('\n', ' ')
            tag = sel.tag_name
            logging.info(f"  [{idx}] Tag: {tag} | Visible Text/Selection: '{text}'")
        except Exception:
            pass
    logging.info("----------------------------------")

def find_element_with_fallbacks(driver, key):
    """
    Tries to find an element using configured list of XPath selectors.
    Returns the first matching element.
    """
    for xpath in SELECTORS[key]:
        try:
            element = driver.find_element(By.XPATH, xpath)
            if element.is_displayed():
                return element
        except NoSuchElementException:
            continue
    return None

def check_value_match(actual, expected, name):
    """
    Compares two values, strips spaces, and prints logs.
    """
    actual_clean = str(actual).strip().lower()
    expected_clean = str(expected).strip().lower()
    
    match = actual_clean == expected_clean
    if match:
        logging.info(f"✓ {name} OK: '{actual}'")
    else:
        logging.warning(f"✗ {name} MISMATCH! Expected: '{expected}', Got: '{actual}'")
    return match

# ---------------------------------------------------------------------------
# MAIN AUTOMATION FLOW
# ---------------------------------------------------------------------------
def run_bot():
    logging.info("Chrome tarayıcısı başlatılıyor...")
    
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    # Custom user-agent
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

    # WebDriver setup using webdriver-manager
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    
    try:
        logging.info(f"Tarayıcı açıldı. Hedef siteye gidiliyor: {TARGET_URL}")
        driver.get(TARGET_URL)
        
        logging.info("=" * 60)
        logging.info("Lütfen tarayıcıda giriş yapın ve gerekli oyun ekranını açın.")
        logging.info("Gerekli değerleri (Tron, Base Bet: 0.00000100, Payout: 2.20009) ayarlayın.")
        logging.info("Hazır olduğunuzda botu başlatmak için bu terminalde ENTER tuşuna basın.")
        logging.info("=" * 60)
        input() # Wait for user input in terminal
        
        logging.info("Bot izleme modu başlatıldı. 5 saniyede bir kontroller yapılacak.")
        
        while True:
            try:
                # Find the "START ROLLING" button
                btn = find_element_with_fallbacks(driver, "start_rolling_btn")
                
                if btn is None:
                    logging.warning("İzleme Butonu ('START ROLLING') bulunamadı! Sayfa yüklenmemiş veya selector güncellenmiş olabilir.")
                    logging.info("Hata tespiti için sayfa elementleri listeleniyor:")
                    dump_page_elements(driver)
                    time.sleep(10)
                    continue
                
                # Check the text on the button
                btn_text = btn.text.strip()
                
                # If the button text contains "START ROLLING" (case insensitive check)
                if "START ROLLING" in btn_text.upper():
                    logging.info(f"Durma tespit edildi. Buton metni: '{btn_text}'. Veriler kontrol ediliyor...")
                    
                    # 1. Check Cryptocurrency
                    crypto_elem = find_element_with_fallbacks(driver, "cryptocurrency")
                    crypto_val = crypto_elem.text.strip() if crypto_elem else "Bulunamadı"
                    
                    # Fallback check if dropdown value is nested/empty, print element inner text
                    if not crypto_val and crypto_elem:
                        crypto_val = crypto_elem.get_attribute("innerText") or crypto_elem.get_attribute("value")
                    
                    # 2. Check Base Bet
                    base_bet_elem = find_element_with_fallbacks(driver, "base_bet")
                    base_bet_val = base_bet_elem.get_attribute("value") if base_bet_elem else "Bulunamadı"
                    
                    # 3. Check Payout
                    payout_elem = find_element_with_fallbacks(driver, "payout")
                    payout_val = payout_elem.get_attribute("value") if payout_elem else "Bulunamadı"
                    
                    # Validate all three conditions
                    crypto_ok = check_value_match(crypto_val, TARGET_CRYPTO, "Cryptocurrency")
                    base_bet_ok = check_value_match(base_bet_val, TARGET_BASE_BET, "Base Bet")
                    payout_ok = check_value_match(payout_val, TARGET_PAYOUT, "Payout")
                    
                    if crypto_ok and base_bet_ok and payout_ok:
                        logging.info("Tüm veriler doğru! Butona tıklanıyor...")
                        driver.execute_script("arguments[0].scrollIntoView(true);", btn)
                        time.sleep(0.5)
                        btn.click()
                        logging.info("Butona başarıyla tıklandı! Aktivite yeniden başlatıldı.")
                    else:
                        logging.warning("Gerekli veriler eşleşmediği için butona tıklanmadı! Lütfen ayarlarınızı kontrol edin.")
                else:
                    # If button text is NOT "START ROLLING" (e.g. "STOP ROLLING"), it's active
                    logging.info(f"Aktivite aktif durumda (Buton: '{btn_text}'). Kontroller geçiliyor.")
                
            except StaleElementReferenceException:
                logging.warning("Stale element hatası alındı. Sayfa yenilenmiş olabilir, bir sonraki döngüde tekrar denenecek.")
            except Exception as e:
                logging.error(f"Döngü sırasında beklenmeyen bir hata oluştu: {e}")
                
            time.sleep(CHECK_INTERVAL_SECONDS)
            
    except KeyboardInterrupt:
        logging.info("Bot kullanıcı tarafından durduruldu.")
    finally:
        logging.info("Tarayıcı kapatılıyor...")
        driver.quit()

if __name__ == "__main__":
    run_bot()
