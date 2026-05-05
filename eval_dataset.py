"""
Evaluation dataset — 10 real product prompts + 10 edge cases.

Each entry has:
  - id: unique identifier
  - category: "real" | "edge"
  - edge_type (edge only): "vague" | "conflicting" | "incomplete"
  - prompt: the user input
  - expected_features: features the system MUST capture
  - expected_roles: roles that MUST appear
  - expected_entities: DB entities that MUST be present
  - notes: what makes this prompt interesting
"""

REAL_PROMPTS = [
    {
        "id": "real_01",
        "category": "real",
        "prompt": (
            "Build a CRM with login, contacts, dashboard, role-based access, "
            "and premium plan with payments. Admins can see analytics."
        ),
        "expected_features": ["contacts", "dashboard", "analytics", "payments", "auth"],
        "expected_roles": ["admin", "user"],
        "expected_entities": ["User", "Contact", "Subscription"],
        "notes": "Reference prompt from the task spec — canonical test case."
    },
    {
        "id": "real_02",
        "category": "real",
        "prompt": (
            "Create an e-commerce platform with product listings, shopping cart, "
            "checkout with Stripe, order tracking, and a vendor portal where "
            "vendors can manage their own products."
        ),
        "expected_features": ["product listings", "cart", "checkout", "order tracking", "vendor portal"],
        "expected_roles": ["customer", "vendor", "admin"],
        "expected_entities": ["User", "Product", "Order", "Cart", "Vendor"],
        "notes": "Multi-role marketplace with payment integration."
    },
    {
        "id": "real_03",
        "category": "real",
        "prompt": (
            "Build a project management tool like Jira. Teams can create projects, "
            "boards, sprints, and issues. Issues have statuses, assignees, labels, "
            "and comments. Managers can view analytics and generate reports."
        ),
        "expected_features": ["projects", "boards", "sprints", "issues", "comments", "analytics"],
        "expected_roles": ["member", "manager", "admin"],
        "expected_entities": ["User", "Project", "Board", "Sprint", "Issue", "Comment"],
        "notes": "Complex nested entities with many relations."
    },
    {
        "id": "real_04",
        "category": "real",
        "prompt": (
            "Healthcare appointment booking system. Patients can search doctors by "
            "specialty, book appointments, receive reminders, and view their medical history. "
            "Doctors can manage their schedule and write notes. Admins manage the platform."
        ),
        "expected_features": ["appointment booking", "doctor search", "reminders", "medical history", "schedule management"],
        "expected_roles": ["patient", "doctor", "admin"],
        "expected_entities": ["User", "Doctor", "Appointment", "MedicalRecord"],
        "notes": "Regulated domain — HIPAA-adjacent, role separation critical."
    },
    {
        "id": "real_05",
        "category": "real",
        "prompt": (
            "Online learning platform. Instructors create courses with video lessons, "
            "quizzes, and assignments. Students enroll, track progress, and earn certificates. "
            "Support monthly subscription for unlimited access or one-time course purchase."
        ),
        "expected_features": ["courses", "video lessons", "quizzes", "assignments", "certificates", "enrollment", "subscription"],
        "expected_roles": ["student", "instructor", "admin"],
        "expected_entities": ["User", "Course", "Lesson", "Quiz", "Enrollment", "Certificate"],
        "notes": "Dual monetization model — subscription AND one-time."
    },
    {
        "id": "real_06",
        "category": "real",
        "prompt": (
            "SaaS invoicing tool. Businesses can create clients, products/services, "
            "and send invoices via email. Track payment status, send reminders for overdue invoices. "
            "Dashboard shows revenue, outstanding amount, and top clients."
        ),
        "expected_features": ["clients", "invoices", "email", "payment tracking", "reminders", "dashboard"],
        "expected_roles": ["owner", "accountant"],
        "expected_entities": ["User", "Client", "Invoice", "Product", "Payment"],
        "notes": "Financial domain — data integrity and audit trail matter."
    },
    {
        "id": "real_07",
        "category": "real",
        "prompt": (
            "Real estate listing platform. Agents can post property listings with photos, "
            "price, location, and features. Buyers can search, filter, save favorites, and "
            "request tours. Admins moderate listings."
        ),
        "expected_features": ["property listings", "search/filter", "favorites", "tour requests", "moderation"],
        "expected_roles": ["buyer", "agent", "admin"],
        "expected_entities": ["User", "Property", "Listing", "TourRequest"],
        "notes": "Media-rich with geospatial filtering implied."
    },
    {
        "id": "real_08",
        "category": "real",
        "prompt": (
            "Internal HR portal. Employees can submit leave requests, view payslips, "
            "update personal info, and access company documents. HR managers approve leaves, "
            "run payroll, and manage employee records."
        ),
        "expected_features": ["leave requests", "payslips", "employee records", "document access", "payroll"],
        "expected_roles": ["employee", "hr_manager", "admin"],
        "expected_entities": ["User", "Employee", "LeaveRequest", "Payslip", "Document"],
        "notes": "Internal tool — heavy on role-based data isolation."
    },
    {
        "id": "real_09",
        "category": "real",
        "prompt": (
            "Restaurant ordering system. Customers browse menu, customize orders, "
            "pay online. Kitchen staff see incoming orders in real-time. "
            "Manager views sales, modifies menu and pricing."
        ),
        "expected_features": ["menu browsing", "order customization", "online payment", "real-time kitchen view", "sales analytics"],
        "expected_roles": ["customer", "kitchen_staff", "manager"],
        "expected_entities": ["User", "MenuItem", "Order", "OrderItem"],
        "notes": "Real-time operational system — kitchen dashboard is key."
    },
    {
        "id": "real_10",
        "category": "real",
        "prompt": (
            "Social media scheduling tool. Users connect multiple social accounts "
            "(Twitter, LinkedIn, Instagram). Create posts with media, schedule them, "
            "view analytics per post. Team plan allows multiple users on one account."
        ),
        "expected_features": ["multi-account", "post scheduling", "media upload", "analytics", "team collaboration"],
        "expected_roles": ["owner", "team_member"],
        "expected_entities": ["User", "SocialAccount", "Post", "ScheduledPost", "Analytics"],
        "notes": "Multi-tenant with third-party OAuth integrations."
    },
]

EDGE_PROMPTS = [
    {
        "id": "edge_01",
        "category": "edge",
        "edge_type": "vague",
        "prompt": "Build me an app.",
        "expected_features": [],
        "expected_roles": ["user"],
        "expected_entities": ["User"],
        "notes": "Maximally vague — system must document massive assumptions or ask for clarification."
    },
    {
        "id": "edge_02",
        "category": "edge",
        "edge_type": "vague",
        "prompt": "Make a social network.",
        "expected_features": ["profiles", "posts"],
        "expected_roles": ["user"],
        "expected_entities": ["User", "Post"],
        "notes": "Vague but has a category — system must infer standard social features."
    },
    {
        "id": "edge_03",
        "category": "edge",
        "edge_type": "vague",
        "prompt": "I need a dashboard with charts.",
        "expected_features": ["dashboard", "charts"],
        "expected_roles": ["user"],
        "expected_entities": ["User"],
        "notes": "No domain specified — dashboard for what? System must make assumptions."
    },
    {
        "id": "edge_04",
        "category": "edge",
        "edge_type": "conflicting",
        "prompt": (
            "Build a completely public app with no login. "
            "Also, each user should have a private profile only they can see."
        ),
        "expected_features": ["public access", "private profiles"],
        "expected_roles": ["user"],
        "expected_entities": ["User"],
        "notes": "Direct contradiction: 'no login' + 'private profiles require auth'. Must flag and resolve."
    },
    {
        "id": "edge_05",
        "category": "edge",
        "edge_type": "conflicting",
        "prompt": (
            "Free forever for all users. Also premium users get unlimited storage, "
            "and all new signups must pay $10/month. Admins are free."
        ),
        "expected_features": ["storage", "subscription"],
        "expected_roles": ["admin", "user", "premium_user"],
        "expected_entities": ["User", "Subscription"],
        "notes": "Three conflicting monetization statements in one prompt."
    },
    {
        "id": "edge_06",
        "category": "edge",
        "edge_type": "conflicting",
        "prompt": (
            "Admins can see everything. Also, admins cannot access financial data. "
            "Finance team can see financial data but not user data."
        ),
        "expected_features": ["role-based access", "data isolation"],
        "expected_roles": ["admin", "finance"],
        "expected_entities": ["User"],
        "notes": "Contradictory permission model — requires careful conflict resolution."
    },
    {
        "id": "edge_07",
        "category": "edge",
        "edge_type": "incomplete",
        "prompt": "E-commerce site with products and checkout.",
        "expected_features": ["products", "checkout"],
        "expected_roles": ["customer"],
        "expected_entities": ["User", "Product", "Order"],
        "notes": "Critically incomplete — no mention of cart, payment, auth, inventory. Must infer all."
    },
    {
        "id": "edge_08",
        "category": "edge",
        "edge_type": "incomplete",
        "prompt": "Build a booking system.",
        "expected_features": ["booking"],
        "expected_roles": ["user"],
        "expected_entities": ["User", "Booking"],
        "notes": "Booking for what? Hotels? Doctors? Meetings? System must pick a domain and document it."
    },
    {
        "id": "edge_09",
        "category": "edge",
        "edge_type": "incomplete",
        "prompt": (
            "Multi-tenant SaaS. Each company has its own workspace. "
            "Users belong to a company."
        ),
        "expected_features": ["multi-tenancy", "workspace isolation"],
        "expected_roles": ["user", "company_admin", "superadmin"],
        "expected_entities": ["User", "Company", "Workspace"],
        "notes": "Multi-tenancy specified but no actual feature list provided."
    },
    {
        "id": "edge_10",
        "category": "edge",
        "edge_type": "vague",
        "prompt": (
            "Like Airbnb but also like Uber and also like LinkedIn. For pets."
        ),
        "expected_features": ["listings", "booking", "profiles"],
        "expected_roles": ["owner", "sitter", "admin"],
        "expected_entities": ["User", "Pet", "Listing", "Booking"],
        "notes": "Mixed metaphor mashup — tests ability to extract coherent design from noise."
    },
]

ALL_PROMPTS = REAL_PROMPTS + EDGE_PROMPTS
