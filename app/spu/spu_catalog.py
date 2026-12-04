"""Details the university website does not list in its program table, keyed by the Thai program name used there.

spu_sync.py takes names, faculties, open status and tuition from www.spu.ac.th and adds these: a stable URL slug
(old slugs kept so existing links still work), the English name, degree, length, skills and careers that the
recommender matches against, and a one-line summary. A program the university adds later still appears without
an entry here, with a generated slug and no skills, until one is written.
"""
from __future__ import annotations

# name_th: (slug, name_en, degree, years, summary, careers, skills)
CATALOG: dict[str, tuple[str, str, str, int, str, str, list[str]]] = {
    "การเป็นเจ้าของธุรกิจและสร้างสรรค์นวัตกรรม": (
        "entrepreneurship-innovation", "Entrepreneurship and Innovation", "บริหารธุรกิจบัณฑิต", 4,
        "เริ่มสร้างธุรกิจของตัวเองตั้งแต่ยังเรียน วางแผนธุรกิจ หาทุน และสร้างนวัตกรรมสินค้าและบริการ",
        "เจ้าของธุรกิจ, Startup Founder, ผู้จัดการธุรกิจครอบครัว, นักพัฒนาธุรกิจ",
        ["ธุรกิจ", "ขายของ", "การตลาด", "ผู้ประกอบการ", "นวัตกรรม", "ความคิดสร้างสรรค์"]),
    "ดิจิทัลอาร์ตส์": (
        "digital-arts", "Digital Arts", "ศิลปบัณฑิต", 4,
        "วาดภาพดิจิทัล ออกแบบตัวละคร ภาพประกอบ และงานศิลปะสำหรับสื่อใหม่",
        "Digital Artist, Illustrator, Concept Artist, Character Designer",
        ["วาดรูป", "drawing", "ศิลปะ", "ออกแบบ", "ภาพประกอบ", "ความคิดสร้างสรรค์"]),
    "คอมพิวเตอร์แอนิเมชันและวิชวลเอฟเฟกต์": (
        "animation-vfx", "Computer Animation and Visual Effects", "ศิลปบัณฑิต", 4,
        "สร้างแอนิเมชัน 2D/3D โมเดลสามมิติ และวิชวลเอฟเฟกต์สำหรับภาพยนตร์ โฆษณา และเกม",
        "Animator, 3D Artist, VFX Artist, Motion Designer",
        ["แอนิเมชัน", "3D", "วาดรูป", "ภาพยนตร์", "ออกแบบ", "เกม"]),
    "การออกแบบอินเทอร์แอคทีฟและเกม": (
        "game-animation", "Interactive and Game Design", "ศิลปบัณฑิต", 4,
        "ออกแบบและพัฒนาเกม ประสบการณ์แบบอินเทอร์แอคทีฟ ตั้งแต่ไอเดีย กราฟิก จนถึงเกมที่เล่นได้จริง",
        "Game Designer, Game Developer, Level Designer, UX/UI Designer",
        ["เกม", "game", "game development", "ออกแบบ", "เขียนโปรแกรม", "วาดรูป", "ความคิดสร้างสรรค์"]),
    "การออกแบบกราฟิก": (
        "graphic-design", "Graphic Design", "ศิลปบัณฑิต", 4,
        "ออกแบบอัตลักษณ์แบรนด์ สื่อสิ่งพิมพ์ สื่อออนไลน์ และงานออกแบบเพื่อการสื่อสาร",
        "Graphic Designer, Art Director, Brand Designer, UI Designer",
        ["ออกแบบ", "graphic", "วาดรูป", "drawing", "ศิลปะ", "ความคิดสร้างสรรค์"]),
    "การสร้างสรรค์อีเวนต์และการจัดการอุตสาหกรรมบันเทิง": (
        "event-entertainment", "Event Creation and Entertainment Management", "นิเทศศาสตรบัณฑิต", 4,
        "คิดและจัดงานอีเวนต์ คอนเสิร์ต และกิจกรรมบันเทิง ตั้งแต่วางแผนจนถึงวันงาน",
        "Event Organizer, Producer, Artist Manager, นักจัดการงานบันเทิง",
        ["อีเวนต์", "บันเทิง", "การสื่อสาร", "พูด", "จัดการ", "ความคิดสร้างสรรค์"]),
    "การออกแบบสื่อสารออนไลน์": (
        "online-communication-design", "Online Communication Design", "นิเทศศาสตรบัณฑิต", 4,
        "สร้างคอนเทนต์และแคมเปญบนโซเชียลมีเดีย ออกแบบสื่อออนไลน์ให้คนสนใจและแชร์ต่อ",
        "Content Creator, Social Media Specialist, Digital Content Planner, Influencer",
        ["คอนเทนต์", "โซเชียลมีเดีย", "การสื่อสาร", "ออกแบบ", "การตลาด", "ถ่ายภาพ"]),
    "สื่อสารการแสดง": (
        "performing-arts-communication", "Performing Arts Communication", "นิเทศศาสตรบัณฑิต", 4,
        "การแสดง การพูดต่อหน้ากล้อง พิธีกร และการสื่อสารผ่านการแสดงบนเวทีและสื่อดิจิทัล",
        "นักแสดง, พิธีกร, ผู้ประกาศ, ครูสอนการแสดง",
        ["การแสดง", "พูด", "การสื่อสาร", "ร้องเพลง", "บันเทิง"]),
    "ภาพยนตร์และสื่อดิจิทัล": (
        "film-digital-media", "Film and Digital Media", "นิเทศศาสตรบัณฑิต", 4,
        "เขียนบท ถ่ายทำ ตัดต่อ และผลิตภาพยนตร์ ซีรีส์ และวิดีโอสำหรับสื่อดิจิทัล",
        "ผู้กำกับ, ช่างภาพ, Video Editor, Content Creator",
        ["ภาพยนตร์", "ถ่ายภาพ", "ตัดต่อ", "วิดีโอ", "การสื่อสาร", "ความคิดสร้างสรรค์"]),
    "ธุรกิจระหว่างประเทศ": (
        "international-business", "International Business", "บริหารธุรกิจบัณฑิต", 4,
        "การค้าและการลงทุนข้ามประเทศ การนำเข้า-ส่งออก และการทำธุรกิจกับต่างชาติ",
        "นักธุรกิจระหว่างประเทศ, เจ้าหน้าที่นำเข้า-ส่งออก, Business Development",
        ["ธุรกิจ", "ภาษาอังกฤษ", "การค้า", "ขายของ", "การสื่อสาร"]),
    "ธุรกิจระหว่างประเทศ Plus : โลจิสติกส์นำเข้า-ส่งออก": (
        "international-business-logistics", "International Business Plus: Import-Export Logistics", "บริหารธุรกิจบัณฑิต",
        4, "ธุรกิจระหว่างประเทศที่เน้นงานนำเข้า-ส่งออก พิธีการศุลกากร และการขนส่งสินค้า",
        "Shipping, Freight Forwarder, เจ้าหน้าที่นำเข้า-ส่งออก, ชิปปิ้ง",
        ["ธุรกิจ", "โลจิสติกส์", "การค้า", "ภาษาอังกฤษ", "การวางแผน"]),
    "การบริหารและการจัดการสมัยใหม่": (
        "modern-management", "Modern Management", "บริหารธุรกิจบัณฑิต", 4,
        "บริหารองค์กร คน และโครงการด้วยเครื่องมือการจัดการสมัยใหม่",
        "ผู้จัดการ, HR, หัวหน้าทีม, นักวางแผนธุรกิจ",
        ["จัดการ", "ธุรกิจ", "ผู้นำ", "การสื่อสาร", "การวางแผน"]),
    "การตลาดดิจิทัล": (
        "digital-marketing", "Digital Marketing", "บริหารธุรกิจบัณฑิต", 4,
        "วางแผนการตลาดออนไลน์ โฆษณา social media วิเคราะห์ข้อมูลลูกค้าและยอดขาย",
        "Digital Marketer, Performance Marketer, Social Media Manager, E-commerce Specialist",
        ["การตลาด", "marketing", "ขายของ", "โซเชียลมีเดีย", "คอนเทนต์", "วิเคราะห์ข้อมูล"]),
    "บริหารธุรกิจ": (
        "business-administration", "Business Administration", "บริหารธุรกิจบัณฑิต", 4,
        "พื้นฐานธุรกิจครบทั้งการตลาด การเงิน การจัดการ และการดำเนินงาน",
        "นักบริหาร, เจ้าของกิจการ, Business Analyst, พนักงานบริษัท",
        ["ธุรกิจ", "จัดการ", "การตลาด", "การเงิน", "ขายของ"]),
    "บริหารธุรกิจ (มุ่งเน้นการเงินและการลงทุน)": (
        "business-finance-investment", "Business Administration (Finance and Investment)", "บริหารธุรกิจบัณฑิต", 4,
        "การเงิน การลงทุน หุ้น และการวางแผนการเงินสำหรับธุรกิจและบุคคล",
        "นักวิเคราะห์การเงิน, เจ้าหน้าที่ธนาคาร, Wealth Planner, นักลงทุน",
        ["การเงิน", "ลงทุน", "ตัวเลข", "คณิตศาสตร์", "วิเคราะห์ข้อมูล", "ธุรกิจ"]),
    "การจัดการธุรกิจ (หลักสูตรนานาชาติ)": (
        "business-management-international", "Business Management (International Program)", "บริหารธุรกิจบัณฑิต", 4,
        "บริหารธุรกิจสอนเป็นภาษาอังกฤษ เรียนร่วมกับเพื่อนต่างชาติ",
        "นักบริหาร, Business Development, งานบริษัทข้ามชาติ",
        ["ธุรกิจ", "ภาษาอังกฤษ", "จัดการ", "การสื่อสาร"]),
    "ธุรกิจระหว่างประเทศ x การบริหารและการจัดการสมัยใหม่ (2 ปริญญา)": (
        "ib-modern-management-dual", "International Business x Modern Management (Dual Degree)", "บริหารธุรกิจบัณฑิต",
        4, "เรียน 2 ปริญญาในเวลาเดียว ธุรกิจระหว่างประเทศคู่กับการจัดการสมัยใหม่",
        "นักธุรกิจระหว่างประเทศ, ผู้จัดการ, Business Development",
        ["ธุรกิจ", "จัดการ", "ภาษาอังกฤษ", "การค้า"]),
    "ธุรกิจระหว่างประเทศ x บริหารธุรกิจ (2 ปริญญา)": (
        "ib-business-administration-dual", "International Business x Business Administration (Dual Degree)",
        "บริหารธุรกิจบัณฑิต", 4, "เรียน 2 ปริญญาในเวลาเดียว ธุรกิจระหว่างประเทศคู่กับบริหารธุรกิจ",
        "นักธุรกิจระหว่างประเทศ, นักบริหาร, เจ้าของกิจการ",
        ["ธุรกิจ", "ภาษาอังกฤษ", "การค้า", "จัดการ"]),
    "ธุรกิจระหว่างประเทศ x การตลาดดิจิทัล (2 ปริญญา)": (
        "ib-digital-marketing-dual", "International Business x Digital Marketing (Dual Degree)", "บริหารธุรกิจบัณฑิต",
        4, "เรียน 2 ปริญญาในเวลาเดียว ธุรกิจระหว่างประเทศคู่กับการตลาดดิจิทัล",
        "Digital Marketer, นักธุรกิจระหว่างประเทศ, E-commerce Specialist",
        ["ธุรกิจ", "การตลาด", "marketing", "ภาษาอังกฤษ", "โซเชียลมีเดีย"]),
    "วิทยาการคอมพิวเตอร์และนวัตกรรมการพัฒนาซอฟต์แวร์": (
        "computer-science", "Computer Science and Software Development Innovation", "วิทยาศาสตรบัณฑิต", 4,
        "อัลกอริทึม การพัฒนาซอฟต์แวร์ เว็บและแอป และการนำ AI มาสร้างนวัตกรรม",
        "Software Developer, Full Stack Developer, AI Engineer, นักวิเคราะห์ระบบ",
        ["เขียนโปรแกรม", "programming", "coding", "คอมพิวเตอร์", "ai", "ปัญญาประดิษฐ์", "แก้ปัญหา", "คณิตศาสตร์"]),
    "เทคโนโลยีสารสนเทศและการสื่อสาร": (
        "information-technology", "Information and Communication Technology", "วิทยาศาสตรบัณฑิต", 4,
        "ระบบสารสนเทศ เครือข่าย Cloud ความปลอดภัยไซเบอร์ และการพัฒนาเว็บ",
        "IT Support, Network Engineer, Cloud Engineer, นักพัฒนาเว็บ, Security Analyst",
        ["คอมพิวเตอร์", "เครือข่าย", "cloud", "เว็บ", "ความปลอดภัยไซเบอร์", "security", "เขียนโปรแกรม"]),
    "วิศวกรรมคอมพิวเตอร์": (
        "computer-engineering", "Computer Engineering", "วิศวกรรมศาสตรบัณฑิต", 4,
        "ฮาร์ดแวร์และซอฟต์แวร์ ระบบฝังตัว IoT เครือข่าย และการพัฒนาระบบ",
        "วิศวกรซอฟต์แวร์, วิศวกรระบบฝังตัว, วิศวกร IoT, Backend Developer",
        ["เขียนโปรแกรม", "programming", "คอมพิวเตอร์", "อิเล็กทรอนิกส์", "IoT", "คณิตศาสตร์", "แก้ปัญหา"]),
    "ธุรกิจการบิน": (
        "aviation-business", "Aviation Business", "บริหารธุรกิจบัณฑิต", 4,
        "ธุรกิจสายการบิน การบริการภาคพื้นและบนเครื่อง และการจัดการสนามบิน",
        "พนักงานต้อนรับบนเครื่องบิน, Ground Staff, เจ้าหน้าที่สายการบิน, เจ้าหน้าที่สนามบิน",
        ["การบิน", "aviation", "เครื่องบิน", "บริการ", "ภาษาอังกฤษ", "การสื่อสาร"]),
    "ธุรกิจการบิน (หลักสูตรนานาชาติ)": (
        "aviation-business-international", "Aviation Business (International Program)", "บริหารธุรกิจบัณฑิต", 4,
        "ธุรกิจการบินสอนเป็นภาษาอังกฤษ เตรียมพร้อมทำงานกับสายการบินนานาชาติ",
        "Cabin Crew, Ground Staff, Airline Officer",
        ["การบิน", "aviation", "เครื่องบิน", "ภาษาอังกฤษ", "บริการ"]),
    "การจัดการบริการธุรกิจเรือสำราญ": (
        "cruise-service-management", "Cruise Service Management", "บริหารธุรกิจบัณฑิต", 4,
        "งานบริการบนเรือสำราญ การโรงแรมบนเรือ และการท่องเที่ยวทางทะเล",
        "พนักงานเรือสำราญ, Hospitality Staff, เจ้าหน้าที่ท่องเที่ยว",
        ["บริการ", "ท่องเที่ยว", "ภาษาอังกฤษ", "การสื่อสาร", "โรงแรม"]),
    "การจัดการธุรกิจโรงแรมและการออกแบบประสบการณ์ท่องเที่ยว": (
        "hotel-tourism-experience", "Hotel Business Management and Tourism Experience Design", "บริหารธุรกิจบัณฑิต", 4,
        "บริหารโรงแรม รีสอร์ต และออกแบบทริปหรือประสบการณ์ท่องเที่ยว",
        "ผู้จัดการโรงแรม, Front Office, Tour Planner, เจ้าหน้าที่ท่องเที่ยว",
        ["โรงแรม", "ท่องเที่ยว", "บริการ", "ภาษาอังกฤษ", "การสื่อสาร"]),
    "การจัดการโลจิสติกส์และโซ่อุปทาน": (
        "logistics-supply-chain", "Logistics and Supply Chain Management", "บริหารธุรกิจบัณฑิต", 4,
        "วางแผนการขนส่ง คลังสินค้า และโซ่อุปทานให้สินค้าถึงลูกค้าเร็วและคุ้มค่า",
        "Logistics Planner, Supply Chain Analyst, ผู้จัดการคลังสินค้า",
        ["โลจิสติกส์", "การวางแผน", "ตัวเลข", "วิเคราะห์ข้อมูล", "จัดการ"]),
    "การจัดการโลจิสติกส์และโซ่อุปทาน x ธุรกิจระหว่างประเทศ": (
        "logistics-international-business-dual", "Logistics and Supply Chain Management x International Business",
        "บริหารธุรกิจบัณฑิต", 4, "โลจิสติกส์คู่กับธุรกิจระหว่างประเทศ เน้นการค้าและขนส่งข้ามประเทศ",
        "Freight Forwarder, เจ้าหน้าที่นำเข้า-ส่งออก, Supply Chain Analyst",
        ["โลจิสติกส์", "ธุรกิจ", "การค้า", "ภาษาอังกฤษ", "การวางแผน"]),
    "การจัดการความปลอดภัยการบิน": (
        "aviation-safety-management", "Aviation Safety Management", "บริหารธุรกิจบัณฑิต", 4,
        "มาตรฐานความปลอดภัยและการรักษาความปลอดภัยในสนามบินและการบิน",
        "Aviation Security Officer, Safety Officer, เจ้าหน้าที่สนามบิน",
        ["การบิน", "aviation", "เครื่องบิน", "ความปลอดภัย", "ภาษาอังกฤษ"]),
    "ภาษาอังกฤษสื่อสารธุรกิจ": (
        "business-english", "Business English Communication", "ศิลปศาสตรบัณฑิต", 4,
        "ภาษาอังกฤษเพื่อการทำงาน การเจรจา การนำเสนอ และการเขียนในธุรกิจ",
        "เจ้าหน้าที่ต่างประเทศ, ล่าม, Customer Relations, เลขานุการ",
        ["ภาษาอังกฤษ", "การสื่อสาร", "พูด", "ภาษา"]),
    "ภาษาญี่ปุ่นเพื่อการสื่อสารธุรกิจ": (
        "business-japanese", "Japanese for Business Communication", "ศิลปศาสตรบัณฑิต", 4,
        "ภาษาญี่ปุ่นและวัฒนธรรมญี่ปุ่นเพื่อทำงานกับบริษัทญี่ปุ่น",
        "ล่ามญี่ปุ่น, เจ้าหน้าที่ประสานงานบริษัทญี่ปุ่น, ไกด์",
        ["ภาษาญี่ปุ่น", "ภาษา", "การสื่อสาร", "ญี่ปุ่น"]),
    "ภาษาจีนสื่อสารธุรกิจ": (
        "business-chinese", "Chinese for Business Communication", "ศิลปศาสตรบัณฑิต", 4,
        "ภาษาจีนเพื่อการทำธุรกิจ การค้า และการทำงานกับบริษัทจีน",
        "ล่ามจีน, เจ้าหน้าที่การค้าไทย-จีน, ไกด์",
        ["ภาษาจีน", "ภาษา", "การสื่อสาร", "ธุรกิจ", "จีน"]),
    "สถาปัตยกรรม": (
        "architecture", "Architecture", "สถาปัตยกรรมศาสตรบัณฑิต", 5,
        "ออกแบบอาคารและพื้นที่ เขียนแบบ ทำโมเดล และงานก่อสร้าง",
        "สถาปนิก, นักออกแบบอาคาร, BIM Modeler",
        ["ออกแบบ", "วาดรูป", "drawing", "สถาปัตยกรรม", "3D", "คณิตศาสตร์"]),
    "การออกแบบภายใน": (
        "interior-design", "Interior Design", "ศิลปบัณฑิต", 4,
        "ออกแบบพื้นที่ภายในบ้าน ร้าน และสำนักงาน เลือกวัสดุ แสง และเฟอร์นิเจอร์",
        "Interior Designer, Decorator, Visualizer",
        ["ออกแบบ", "วาดรูป", "ตกแต่ง", "3D", "ความคิดสร้างสรรค์"]),
    "การบัญชี": (
        "accounting", "Accounting", "บัญชีบัณฑิต", 4,
        "การบัญชี ภาษี การสอบบัญชี และการวิเคราะห์งบการเงิน",
        "นักบัญชี, ผู้สอบบัญชี, นักวิเคราะห์การเงิน, ที่ปรึกษาภาษี",
        ["บัญชี", "ตัวเลข", "คณิตศาสตร์", "math", "การเงิน", "ละเอียด"]),
    "นิติศาสตร์": (
        "business-law", "Law", "นิติศาสตรบัณฑิต", 4,
        "กฎหมายแพ่ง อาญา ธุรกิจ และการว่าความ",
        "ทนายความ, นิติกร, ที่ปรึกษากฎหมาย, อัยการ, ผู้พิพากษา",
        ["กฎหมาย", "law", "การอ่าน", "การโต้แย้ง", "พูด", "วิเคราะห์"]),
    "Business Administration": (
        "bba-international", "Business Administration (International College)", "Bachelor of Business Administration", 4,
        "บริหารธุรกิจหลักสูตรนานาชาติของ Sripatum University International College",
        "Business Manager, Marketing Executive, Entrepreneur",
        ["ธุรกิจ", "ภาษาอังกฤษ", "จัดการ", "การตลาด"]),
    "International Airline Business": (
        "international-airline-business", "International Airline Business", "Bachelor of Business Administration", 4,
        "ธุรกิจสายการบินหลักสูตรนานาชาติ สอนเป็นภาษาอังกฤษ",
        "Cabin Crew, Airline Officer, Ground Staff",
        ["การบิน", "aviation", "เครื่องบิน", "ภาษาอังกฤษ", "บริการ"]),
    "UK Degree Pathway Programme": (
        "uk-degree-pathway", "UK Degree Pathway Programme", "Pathway to a UK bachelor's degree", 4,
        "เรียนที่ศรีปทุมก่อน แล้วต่อปริญญาตรีกับมหาวิทยาลัยในสหราชอาณาจักร",
        "ขึ้นกับสาขาที่เลือกเรียนต่อ",
        ["ภาษาอังกฤษ", "เรียนต่อต่างประเทศ", "ธุรกิจ"]),
    "Bachelor of Fine Applied Arts in Game & Interactive Media(GDA)": (
        "gda-game-interactive-media", "Game & Interactive Media (GDA)", "Bachelor of Fine Applied Arts", 4,
        "เกมและสื่ออินเทอร์แอคทีฟ หลักสูตรนานาชาติของ SPU The Global Design Academy",
        "Game Designer, Game Artist, Interactive Media Designer",
        ["เกม", "game", "game development", "ออกแบบ", "ภาษาอังกฤษ", "วาดรูป"]),
    "Bachelor of Business Administration in Brand & Fashion Entrepreneurship(GDA)": (
        "gda-brand-fashion", "Brand & Fashion Entrepreneurship (GDA)", "Bachelor of Business Administration", 4,
        "สร้างแบรนด์และธุรกิจแฟชั่น หลักสูตรนานาชาติของ SPU The Global Design Academy",
        "Fashion Entrepreneur, Brand Manager, Fashion Marketer",
        ["แฟชั่น", "ธุรกิจ", "ออกแบบ", "การตลาด", "ภาษาอังกฤษ"]),
    "วิศวกรรมไฟฟ้า": (
        "electrical-engineering", "Electrical Engineering", "วิศวกรรมศาสตรบัณฑิต", 4,
        "ระบบไฟฟ้ากำลัง เครื่องจักรไฟฟ้า และพลังงาน (เรียนนอกเวลาราชการ)",
        "วิศวกรไฟฟ้า, วิศวกรพลังงาน, วิศวกรซ่อมบำรุง",
        ["ไฟฟ้า", "อิเล็กทรอนิกส์", "คณิตศาสตร์", "ฟิสิกส์", "แก้ปัญหา"]),
    "วิศวกรรมโยธา": (
        "civil-engineering", "Civil Engineering", "วิศวกรรมศาสตรบัณฑิต", 4,
        "ออกแบบและควบคุมงานก่อสร้าง อาคาร ถนน และสะพาน (เรียนนอกเวลาราชการ)",
        "วิศวกรโยธา, วิศวกรควบคุมงาน, วิศวกรโครงสร้าง",
        ["ก่อสร้าง", "คณิตศาสตร์", "ฟิสิกส์", "ออกแบบ", "แก้ปัญหา"]),
    "วิศวกรรมเครื่องกล": (
        "mechanical-engineering", "Mechanical Engineering", "วิศวกรรมศาสตรบัณฑิต", 4,
        "เครื่องจักร เครื่องยนต์ ระบบทำความเย็น และการออกแบบชิ้นส่วน (เรียนนอกเวลาราชการ)",
        "วิศวกรเครื่องกล, วิศวกรซ่อมบำรุง, วิศวกรออกแบบ",
        ["เครื่องยนต์", "ช่าง", "คณิตศาสตร์", "ฟิสิกส์", "แก้ปัญหา"]),
    "วิศวกรรมอุตสาหการและการจัดการ": (
        "industrial-engineering", "Industrial Engineering and Management", "วิศวกรรมศาสตรบัณฑิต", 4,
        "ปรับปรุงกระบวนการผลิต ลดต้นทุน และบริหารโรงงานให้มีประสิทธิภาพ",
        "วิศวกรอุตสาหการ, วิศวกรการผลิต, วิศวกรคุณภาพ",
        ["โรงงาน", "การผลิต", "คณิตศาสตร์", "จัดการ", "วิเคราะห์ข้อมูล", "แก้ปัญหา"]),
    "วิศวกรรมระบบราง (ทุนแลกเปลี่ยนเรียนที่จีน 1 ปี)": (
        "railway-engineering", "Railway Engineering", "วิศวกรรมศาสตรบัณฑิต", 4,
        "ระบบรถไฟและรถไฟฟ้า การเดินรถ และการซ่อมบำรุง พร้อมทุนแลกเปลี่ยนไปเรียนที่จีน 1 ปี",
        "วิศวกรระบบราง, วิศวกรซ่อมบำรุงรถไฟฟ้า, เจ้าหน้าที่ควบคุมการเดินรถ",
        ["รถไฟ", "ไฟฟ้า", "ช่าง", "คณิตศาสตร์", "ภาษาจีน", "แก้ปัญหา"]),
    "วิศวกรรมหุ่นยนต์และระบบอัตโนมัติ": (
        "robotics-engineering", "Robotics and Automation Engineering", "วิศวกรรมศาสตรบัณฑิต", 4,
        "ออกแบบหุ่นยนต์ ระบบควบคุม PLC และระบบอัตโนมัติในโรงงาน",
        "วิศวกรหุ่นยนต์, วิศวกรระบบอัตโนมัติ, วิศวกรควบคุม",
        ["หุ่นยนต์", "robot", "อิเล็กทรอนิกส์", "เขียนโปรแกรม", "คณิตศาสตร์", "แก้ปัญหา"]),
}

# faculty slug on the source page (tbody id without "ma-") -> English name, when the fee page has none
FACULTY_EN = {
    "entrepreneur": "School of Entrepreneurship", "digitalmedia": "School of Digital Media",
    "commarts": "School of Communication Arts", "business": "School of Business Administration",
    "informatics": "School of Information Technology", "cath": "College of Aviation, Tourism and Hospitality",
    "logistics": "College of Logistics, Aviation and Smart Mobility", "liberal-arts": "School of Liberal Arts",
    "arch": "School of Architecture and Design", "account": "School of Accountancy", "law": "School of Law",
    "graduate": "Sripatum University International College", "gda": "SPU The Global Design Academy",
    "engineer": "School of Engineering",
}
