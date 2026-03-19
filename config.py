import os

PORT = int(os.getenv('PORT', 5000))
JWT_SECRET = os.getenv('JWT_SECRET', 'qpmc_secret_2026_change_this')
ESP_SECRET = os.getenv('ESP_SECRET', 'esp_secret')
DB_PATH = os.getenv('DB_PATH', 'qpmc.db')

VAPID_PUBLIC_KEY  = os.getenv('VAPID_PUBLIC_KEY', '')
VAPID_PRIVATE_KEY = os.getenv('VAPID_PRIVATE_KEY', '')
VAPID_EMAIL       = os.getenv('VAPID_EMAIL', 'mailto:admin@qpmc.uz')
