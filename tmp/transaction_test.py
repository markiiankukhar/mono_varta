import csv
import json
import random
import sqlite3
from datetime import datetime, timezone
import io

DB_NAME = "finance_practice.db"

# 1. Source Data Parsing
RAW_TRANSACTIONS = json.loads('''[
    {"id": "iwAGcicp30__va6TmQ", "time": 1769789408, "description": "Osama Sushi", "mcc": 5814, "originalMcc": 5814, "amount": -83300, "operationAmount": -83300, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 870399, "hold": false, "receiptId": "447A-PH4K-KK43-AKBA"},
    {"id": "k86Ro1hbHope0ZNg7g", "time": 1769787069, "description": "Часткове зняття банки «Monthly»", "mcc": 4829, "originalMcc": 4829, "amount": 300000, "operationAmount": 300000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 953699, "hold": false},
    {"id": "vjmdbUk1WJOmouc2kA", "time": 1769784904, "description": "Battle.net", "mcc": 5818, "originalMcc": 5818, "amount": -161115, "operationAmount": -159900, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 653699, "hold": false, "receiptId": "E46K-2KMB-HK3X-M5A2"},
    {"id": "9Yb4M5mcx_cRKcXnlQ", "time": 1769771913, "description": "Від: OLX_DOSTAVKA UAPAY", "mcc": 6012, "originalMcc": 6012, "amount": 144900, "operationAmount": 144900, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 814814, "hold": false, "counterName": "OLX_DOSTAVKA UAPAY"},
    {"id": "LiGUEKh3Vu53h84ODQ", "time": 1769664857, "description": "Apple", "mcc": 5818, "originalMcc": 5818, "amount": -4266, "operationAmount": -99, "currencyCode": 840, "commissionRate": 0, "cashbackAmount": 0, "balance": 669914, "hold": false, "receiptId": "P42C-6127-TCM7-KECP"},
    {"id": "Qq2ANBqK7a1v29T6Ow", "time": 1769634799, "description": "Від: MONODirectR", "mcc": 4829, "originalMcc": 4829, "amount": 140000, "operationAmount": 140000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 674180, "hold": false, "counterName": "MONODirectR"},
    {"id": "CXdlqEeNeHGwlwaQnQ", "time": 1769634574, "description": "GymBeam", "mcc": 5499, "originalMcc": 5499, "amount": -428900, "operationAmount": -428900, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 534180, "hold": false, "receiptId": "6HEE-5339-0M3X-AE4K"},
    {"id": "sdmSEgSY9mvZspIZZg", "time": 1769537861, "description": "Укрпошта", "mcc": 9402, "originalMcc": 9402, "amount": -56000, "operationAmount": -56000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 963080, "hold": false, "receiptId": "H919-902B-2P2T-PPB0"},
    {"id": "eyrve_T9TNKYvgUL2w", "time": 1769520909, "description": "ФОП Дюденко Вікторія Василівна", "mcc": 4829, "originalMcc": 4829, "amount": -33000, "operationAmount": -33000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1019080, "hold": false, "receiptId": "ABXT-0CX6-PBHH-3906"},
    {"id": "7e2TCpu3WadwO0omvA", "time": 1769342460, "description": "Від: Юлія Петрушинська", "mcc": 4829, "originalMcc": 4829, "amount": 65000, "operationAmount": 65000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1052080, "hold": false},
    {"id": "IYtzMHXv3BFRyakEtw", "time": 1769342319, "description": "Сільпо", "mcc": 5411, "originalMcc": 5411, "amount": -69795, "operationAmount": -69795, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 987080, "hold": false, "receiptId": "A91P-K7X7-TK73-9EX7"},
    {"id": "N4mjS91p14xsNOLHaA", "time": 1769290840, "description": "Поповнення «Monthly»", "mcc": 4829, "originalMcc": 4829, "amount": -300000, "operationAmount": -300000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1056875, "hold": false, "receiptId": "6C17-A9KB-XKPK-EHPB"},
    {"id": "sLHUM7WDJe-rTdCR7A", "time": 1769290808, "description": "Temu", "mcc": 5262, "originalMcc": 5311, "amount": -64661, "operationAmount": -1494, "currencyCode": 840, "commissionRate": 0, "cashbackAmount": 0, "balance": 1356875, "hold": false, "receiptId": "7T94-E3A4-B0M7-C6KA"},
    {"id": "yJlMqfsoHqHx9lgL7w", "time": 1769262587, "description": "Від: Bondarchuk Nazarii", "mcc": 6012, "originalMcc": 6012, "amount": 6000, "operationAmount": 6000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1421536, "hold": false, "counterName": "Bondarchuk Nazarii"},
    {"id": "t2FRa6m8jdNqAJ5GXg", "time": 1769257330, "description": "Від: Borys Khrystyna", "mcc": 6012, "originalMcc": 6012, "amount": 430000, "operationAmount": 430000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1415536, "hold": false, "counterName": "Borys Khrystyna"},
    {"id": "dvFzLfWluEc5Fk3wtQ", "time": 1769245523, "description": "YouTube", "mcc": 5817, "originalMcc": 5815, "amount": -14900, "operationAmount": -14900, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 985536, "hold": false, "receiptId": "8153-K8T6-MH74-C2B1"},
    {"id": "uDa7djGlxAn3ZNCAeg", "time": 1769003670, "description": "ФОП Чопей Олена Валеріївна", "mcc": 4829, "originalMcc": 4829, "amount": -600000, "operationAmount": -600000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1000436, "hold": false, "receiptId": "0C7E-AM0C-075P-0146"},
    {"id": "QET825ztzTCqOQ3UUw", "time": 1769003604, "description": "Часткове зняття банки «Monthly»", "mcc": 4829, "originalMcc": 4829, "amount": 600000, "operationAmount": 600000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1600436, "hold": false},
    {"id": "M5yQXZCpiQdYO9cGDg", "time": 1768980447, "description": "Теща", "mcc": 4829, "originalMcc": 4829, "amount": -15000, "operationAmount": -15000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1000436, "hold": false, "receiptId": "X985-PPPT-AP17-E2HB"},
    {"id": "wRpWzVndsSgPO2NBHw", "time": 1768980427, "description": "Від: MONODirectR", "mcc": 4829, "originalMcc": 4829, "amount": 11000, "operationAmount": 11000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1015436, "hold": false, "counterName": "MONODirectR"},
    {"id": "ViYEyCP-8WbVdQhi0Q", "time": 1768918700, "description": "535528****2814", "comment": "Переказ власних коштів", "mcc": 4829, "originalMcc": 4829, "amount": -450000, "operationAmount": -450000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1004436, "hold": false, "receiptId": "M85X-711E-HT9T-M8MM"},
    {"id": "SOi0aBblg24wiri95g", "time": 1768918669, "description": "Виплата банки «Pillow»", "mcc": 4829, "originalMcc": 4829, "amount": 400000, "operationAmount": 400000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1454436, "hold": false},
    {"id": "ZSm9DKXSoOE8kMQfNw", "time": 1768906809, "description": "473121****1638", "mcc": 4829, "originalMcc": 4829, "amount": -502513, "operationAmount": -502513, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1054436, "hold": false, "receiptId": "8CAH-391K-53X6-4BH9"},
    {"id": "w-vgRdrL7c5z01B0fA", "time": 1768905815, "description": "WayForPay", "mcc": 5732, "originalMcc": 5732, "amount": -151900, "operationAmount": -151900, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1556949, "hold": false, "receiptId": "AEPT-CP0P-2935-8CCT"},
    {"id": "WIyl1EtpuE6SpU11gQ", "time": 1768904462, "description": "WWW.FILAB.COMPANY", "mcc": 7392, "originalMcc": 7392, "amount": -391202, "operationAmount": -9000, "currencyCode": 840, "commissionRate": 0, "cashbackAmount": 0, "balance": 1708849, "hold": false, "receiptId": "65BP-122H-BAEC-2X9H"},
    {"id": "sGrmQidczPD-lvmRRg", "time": 1768904442, "description": "Часткове зняття банки «Pillow»", "mcc": 4829, "originalMcc": 4829, "amount": 1100000, "operationAmount": 1100000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 2100051, "hold": false},
    {"id": "TKY1U4GCDOspOTFL9w", "time": 1768903227, "description": "Переказ на картку", "mcc": 4829, "originalMcc": 4829, "amount": -4800300, "operationAmount": -110435, "currencyCode": 840, "commissionRate": 0, "cashbackAmount": 0, "balance": 1000051, "hold": false},
    {"id": "H-JD0BFRG90e3vVXUQ", "time": 1768903205, "description": "Київстар\\n+380632804004", "mcc": 4814, "originalMcc": 4814, "amount": -12800, "operationAmount": -12800, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 5800351, "hold": false, "receiptId": "K9MH-3CPB-E3X8-13BB"},
    {"id": "-T4ifwCPuySPzDHRag", "time": 1768903162, "description": "Поповнення «Monthly»", "mcc": 4829, "originalMcc": 4829, "amount": -600000, "operationAmount": -600000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 5813151, "hold": false, "receiptId": "K9EK-1HBC-ET85-7735"},
    {"id": "_J6Nc2gPADuFhy-vXw", "time": 1768903145, "description": "Поповнення «Monthly»", "mcc": 4829, "originalMcc": 4829, "amount": -300000, "operationAmount": -300000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 6413151, "hold": false, "receiptId": "T1A7-H49E-H1TB-PX0M"},
    {"id": "3Aud3xQut4l4hXehFA", "time": 1768903126, "description": "Поповнення «Monthly»", "mcc": 4829, "originalMcc": 4829, "amount": -250000, "operationAmount": -250000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 6713151, "hold": false, "receiptId": "B8MA-PT81-CPC5-6209"},
    {"id": "4zfZWO_iWgzAG8vRYg", "time": 1768903089, "description": "Електроенергія", "mcc": 4900, "originalMcc": 4900, "amount": -170640, "operationAmount": -170640, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 6963151, "hold": false, "receiptId": "CEK0-T53C-XXCT-6H1X"},
    {"id": "KWTTp9DE6id3jFHH9g", "time": 1768903085, "description": "Газ", "mcc": 4900, "originalMcc": 4900, "amount": -136508, "operationAmount": -136508, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 7133791, "hold": false, "receiptId": "X21E-9P31-MB62-A163"},
    {"id": "ZkDjQDdyWBbnU3kCLw", "time": 1768903080, "description": "Газ (доставлення)", "mcc": 4900, "originalMcc": 4900, "amount": -15085, "operationAmount": -15085, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 7270299, "hold": false, "receiptId": "3BT0-5XPA-E339-KH1P"},
    {"id": "WW1w6pSeovQ5NkECgw", "time": 1768903019, "description": "Поповнення «На дитинку🥹»", "comment": "Поповнення рахунку банки дружини", "mcc": 4829, "originalMcc": 4829, "amount": -400000, "operationAmount": -400000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 7285384, "hold": false, "receiptId": "0218-4CXH-4EB3-AKK1"},
    {"id": "gy4vM-VVRFLTNYUZqQ", "time": 1768902994, "description": "Юля 💛", "comment": "Переказ коштів дружині", "mcc": 4829, "originalMcc": 4829, "amount": -1300000, "operationAmount": -1300000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 7685384, "hold": false, "receiptId": "0CA4-X806-BA83-84CE"},
    {"id": "P3HONRrksObKgRPDlA", "time": 1768902960, "description": "Від: Петрушинський Олексій Олегович", "comment": "Переказ власних коштів", "mcc": 4829, "originalMcc": 4829, "amount": 8320000, "operationAmount": 8320000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 8985384, "hold": false},
    {"id": "xAeaD2ixYVj5V4HzSg", "time": 1768815623, "description": "FOP Bahlyk Liliia Yevh", "mcc": 5331, "originalMcc": 5331, "amount": -70000, "operationAmount": -70000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 665384, "hold": false, "receiptId": "A314-9EKK-6P33-CK1M"},
    {"id": "RM4NQEMt4IWMfXytMA", "time": 1768806793, "description": "Щомісячний платіж RozetkaPay", "mcc": 4829, "originalMcc": 4829, "amount": -99975, "operationAmount": -99975, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 735384, "hold": false, "receiptId": "X1HX-4E96-8CXX-K28M"},
    {"id": "aOqQqRSl4Y4q4A6vLA", "time": 1768730990, "description": "Близенько", "mcc": 5411, "originalMcc": 5411, "amount": -31194, "operationAmount": -31194, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 835359, "hold": false, "receiptId": "PKEM-C66P-E9BC-HC14"},
    {"id": "JUe52HNm_IajthlvLg", "time": 1768729706, "description": "Термінал А-Банку", "mcc": 4829, "originalMcc": 4829, "amount": 30000, "operationAmount": 30000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 866553, "hold": false},
    {"id": "z5Q4a8aCaPhEAqGmMg", "time": 1768728968, "description": "Від: MONODirectR", "mcc": 4829, "originalMcc": 4829, "amount": 27000, "operationAmount": 27000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 836553, "hold": false, "counterName": "MONODirectR"},
    {"id": "wD87lguQY3_GCkvM_g", "time": 1768507474, "description": "Temu", "mcc": 5262, "originalMcc": 5311, "amount": -196036, "operationAmount": -4490, "currencyCode": 840, "commissionRate": 0, "cashbackAmount": 0, "balance": 809553, "hold": false, "receiptId": "P2H6-045A-4K3T-E27T"},
    {"id": "QOEGOBKq01nkl-wK7A", "time": 1768390550, "description": "Поповнення «Pillow»", "mcc": 4829, "originalMcc": 4829, "amount": -160000, "operationAmount": -160000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1005589, "hold": false, "receiptId": "K9P5-03XB-7H98-K22C"},
    {"id": "Z4lLT_wlMX0VbeEhCQ", "time": 1768390541, "description": "Від: MONODirectR", "mcc": 4829, "originalMcc": 4829, "amount": 160000, "operationAmount": 160000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1165589, "hold": false, "counterName": "MONODirectR"},
    {"id": "5uzUIJaVqOg26ShOJg", "time": 1768388144, "description": "516874****8827", "mcc": 4829, "originalMcc": 4829, "amount": -561809, "operationAmount": -561809, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1005589, "hold": false, "receiptId": "959B-77AH-9XA2-XH9B"},
    {"id": "vhovI4s-kxn3GQOqVQ", "time": 1768388109, "description": "Часткове зняття банки «Pillow»", "mcc": 4829, "originalMcc": 4829, "amount": 600000, "operationAmount": 600000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1567398, "hold": false},
    {"id": "BEH5Xuhq4FbFPoBOAA", "time": 1768327124, "description": "Сільпо", "mcc": 5411, "originalMcc": 5411, "amount": -40476, "operationAmount": -40476, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 967398, "hold": false, "receiptId": "01B6-6TKC-5XA6-78CP"},
    {"id": "V_3qTOQMX381KekLfQ", "time": 1768324209, "description": "Бурдяк Надія Юріївна", "mcc": 4829, "originalMcc": 4829, "amount": -263500, "operationAmount": -263500, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1007874, "hold": false, "receiptId": "1KEB-8XX2-3ACA-K55K"},
    {"id": "GIPbUqNIl7g1UnKqjw", "time": 1768324151, "description": "Часткове зняття банки «Pillow»", "mcc": 4829, "originalMcc": 4829, "amount": 60000, "operationAmount": 60000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1271374, "hold": false},
    {"id": "e4iGSzzC0ViHIugTFA", "time": 1768324112, "description": "Часткове зняття банки «Pillow»", "mcc": 4829, "originalMcc": 4829, "amount": 340000, "operationAmount": 340000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1211374, "hold": false},
    {"id": "sRDLfvRUrgtVsk9anQ", "time": 1768319846, "description": "CENTRE ZDOROV RODYNY", "mcc": 8062, "originalMcc": 8062, "amount": -130000, "operationAmount": -130000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 871374, "hold": false, "receiptId": "K4A0-PCA3-373X-5265"},
    {"id": "4tdIduQkv7fL1biMLw", "time": 1768236451, "description": "Поповнення «Pillow»", "mcc": 4829, "originalMcc": 4829, "amount": -1540000, "operationAmount": -1540000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1001374, "hold": false, "receiptId": "6CXH-21KB-7618-23HP"},
    {"id": "zZZubxwAA6afLTfA-w", "time": 1768233419, "description": "UNIQA", "mcc": 6300, "originalMcc": 6300, "amount": -363400, "operationAmount": -363400, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 2541374, "hold": false, "receiptId": "5ET2-HKAH-974M-2CK3"},
    {"id": "mHmvgf5UpsdFSgtBIA", "time": 1768069008, "description": "FOP Titova Kseniia Vla", "mcc": 5631, "originalMcc": 5631, "amount": -200000, "operationAmount": -200000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 2904774, "hold": false, "receiptId": "XACB-7567-296T-10B0"},
    {"id": "BAAyimuWbC3vJicl6g", "time": 1768052884, "description": "Термінал EasyPay", "mcc": 4829, "originalMcc": 4829, "amount": 200000, "operationAmount": 200000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 3104774, "hold": false},
    {"id": "LPF00J7VM3no9oWC1Q", "time": 1767423656, "description": "Від: Софія Козак", "mcc": 4829, "originalMcc": 4829, "amount": 3000, "operationAmount": 3000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 2904774, "hold": false},
    {"id": "XVop7EX_mGqUYqUanQ", "time": 1767361582, "description": "Виплата банки «Gifts»", "mcc": 4829, "originalMcc": 4829, "amount": 1200000, "operationAmount": 1200000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 2901774, "hold": false},
    {"id": "PMe2PpPZNnhkOvwgfQ", "time": 1767358473, "description": "Від: Юлія Петрушинська", "mcc": 4829, "originalMcc": 4829, "amount": 700000, "operationAmount": 700000, "currencyCode": 980, "commissionRate": 0, "cashbackAmount": 0, "balance": 1701774, "hold": false}
]''')

# 2. Mocking Data Foundations (2026 Focus)
first_names = ["John", "Jane", "Alex", "Emily", "Michael", "Sarah", "David", "Jessica", "Chris", "Ashley"]
last_names = ["Smith", "Doe", "Jones", "Brown", "Davis", "Miller", "Wilson", "Moore", "Taylor", "Anderson"]

# Generate exactly 10 users
users_data = []
for i in range(1, 11):
    fn = first_names[i - 1]
    ln = last_names[i - 1]
    users_data.append({
        "id": i,
        "first_name": fn,
        "last_name": ln,
        "token": f"tkn_{random.randint(100000, 999999)}",
        "email": f"{fn.lower()}.{ln.lower()}@example.com"
    })

# Constraints for 2026 Epoch ranges
START_2026 = int(datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc).timestamp())
END_2026 = int(datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc).timestamp())

transactions_data = []
tx_counter = 1

for user in users_data:
    num_tx = random.randint(50, 100)
    for _ in range(num_tx):
        template = random.choice(RAW_TRANSACTIONS)

        # Synthesize a realistic time mutation for 2026
        random_time = random.randint(START_2026, END_2026)

        # Synthesize identifiers to maintain uniqueness constraints
        tx_id = f"{template['id'][:10]}_{tx_counter:05d}"
        tx_counter += 1

        transactions_data.append({
            "id": tx_id,
            "user_id": user["id"],
            "time": random_time,
            "description": template["description"],
            "comment": template.get("comment"),
            "mcc": template["mcc"],
            "originalMcc": template["originalMcc"],
            "amount": template["amount"],
            "operationAmount": template["operationAmount"],
            "currencyCode": template["currencyCode"],
            "commissionRate": template["commissionRate"],
            "cashbackAmount": template["cashbackAmount"],
            "balance": template["balance"],
            "hold": int(template["hold"]),
            "receiptId": template.get("receiptId"),
            "counterName": template.get("counterName")
        })

# 3. Memory-buffered CSV Generation
users_csv = io.StringIO()
user_fields = ["id", "first_name", "last_name", "token", "email"]
writer = csv.DictWriter(users_csv, fieldnames=user_fields)
writer.writeheader()
writer.writerows(users_data)

tx_csv = io.StringIO()
tx_fields = [
    "id", "user_id", "time", "description", "comment", "mcc", "originalMcc",
    "amount", "operationAmount", "currencyCode", "commissionRate",
    "cashbackAmount", "balance", "hold", "receiptId", "counterName"
]
writer = csv.DictWriter(tx_csv, fieldnames=tx_fields)
writer.writeheader()
writer.writerows(transactions_data)

# Reset buffer streams for execution step
users_csv.seek(0)
tx_csv.seek(0)

# 4. Target SQLite DDL and Copy Strategy
conn = sqlite3.connect(DB_NAME)
cursor = conn.cursor()

# Enable foreign keys explicitly
cursor.execute("PRAGMA foreign_keys = ON;")

cursor.execute("""
               CREATE TABLE IF NOT EXISTS users
               (
                   id
                   INTEGER
                   PRIMARY
                   KEY,
                   first_name
                   TEXT
                   NOT
                   NULL,
                   last_name
                   TEXT
                   NOT
                   NULL,
                   token
                   TEXT
                   UNIQUE
                   NOT
                   NULL,
                   email
                   TEXT
                   UNIQUE
                   NOT
                   NULL
               );
               """)

cursor.execute("""
               CREATE TABLE IF NOT EXISTS transactions
               (
                   id
                   TEXT
                   PRIMARY
                   KEY,
                   user_id
                   INTEGER
                   NOT
                   NULL,
                   time
                   INTEGER
                   NOT
                   NULL,
                   description
                   TEXT,
                   comment
                   TEXT,
                   mcc
                   INTEGER,
                   originalMcc
                   INTEGER,
                   amount
                   INTEGER,
                   operationAmount
                   INTEGER,
                   currencyCode
                   INTEGER,
                   commissionRate
                   INTEGER,
                   cashbackAmount
                   INTEGER,
                   balance
                   INTEGER,
                   hold
                   INTEGER,
                   receiptId
                   TEXT,
                   counterName
                   TEXT,
                   FOREIGN
                   KEY
               (
                   user_id
               ) REFERENCES users
               (
                   id
               )
                   );
               """)

# Load CSV streams directly via Cursor iteration
user_reader = csv.DictWriter(io.StringIO(), fieldnames=user_fields)  # Template setup logic
csv_reader = csv.DictReader(users_csv)
cursor.executemany("""
                   INSERT INTO users (id, first_name, last_name, token, email)
                   VALUES (:id, :first_name, :last_name, :token, :email);
                   """, csv_reader)

csv_reader_tx = csv.DictReader(tx_csv)
cursor.executemany("""
                   INSERT INTO transactions (id, user_id, time, description, comment, mcc, originalMcc,
                                             amount, operationAmount, currencyCode, commissionRate,
                                             cashbackAmount, balance, hold, receiptId, counterName)
                   VALUES (:id, :user_id, :time, :description, :comment, :mcc, :originalMcc,
                           :amount, :operationAmount, :currencyCode, :commissionRate,
                           :cashbackAmount, :balance, :hold, :receiptId, :counterName);
                   """, csv_reader_tx)

conn.commit()

# Verify operational completeness
print("Validation metrics:")
print(f"Total Users inserted: {cursor.execute('SELECT COUNT(*) FROM users;').fetchone()[0]}")
print(f"Total Transactions inserted: {cursor.execute('SELECT COUNT(*) FROM transactions;').fetchone()[0]}")
print(
    f"2026 bound validations passed: {cursor.execute('SELECT COUNT(*) FROM transactions WHERE time BETWEEN 1767225600 AND 1798761599;').fetchone()[0]}")

conn.close()