Act as a Senior Product Manager, SaaS Architect, Solution Architect, Business Analyst, UX Designer, and Technical Lead.

I am planning to build a SaaS application inspired by Testimonial.to, but initially as a minimal, commercially viable MVP.

Your task is NOT to write code.

Instead, I want you to act as a product discovery team and generate a complete, professional System Requirements Specification (SRS) and Product Requirements Document (PRD) based on the business idea described below.

==================================================
PROJECT OVERVIEW
==================================================

The product is a customer testimonial collection and management platform.

The goal is to help businesses collect customer testimonials through shareable public pages, manage those testimonials from an admin dashboard, and publish them on external websites using embeddable widgets.

The product follows a freemium business model.

==================================================
CORE WORKFLOW
==================================================

1. User registers an account.

2. User logs in and accesses a dashboard.

3. User creates one or more "Spaces".

4. A Space contains:
   - Title
   - Subtitle
   - Theme
   - Configurable form fields
   - Optional rating collection

5. After creating a Space:
   - System generates a public URL
   - User can share the URL with customers

6. Customers can visit the public URL without authentication.

7. Customers submit testimonials.

8. Submitted testimonials appear in the user's Inbox.

9. User can manage testimonials.

10. User can generate embed widgets.

11. Widgets can be embedded on any website.

12. User can upgrade from Free Plan to Paid Plan via Stripe.

==================================================
SPACE CONFIGURATION
==================================================

Each Space should support:

Required fields by default:

- Full Name (Required)
- Email Address (Required)

Additional configurable fields:

- Company Name
- Job Title
- Website
- Social Media Links
- Profile Photo
- Profile Image
- Custom Question Fields

For each field:

- Enable/Disable
- Required/Optional

User can choose whether ratings are:

- Enabled
- Disabled

If enabled:

Rating scale should be configurable.

==================================================
PUBLIC TESTIMONIAL PAGE
==================================================

Visitors should see:

- Space title
- Subtitle
- Questions/prompts
- Branding/theme

Visitors can submit:

- Configured form fields
- Testimonial text
- Rating (optional)

Consent options:

- Allow public display
- Allow social media sharing

Submission success page:

Show friendly confirmation message.

Recommend modern approaches:

- GIFs
- Memes
- Fun success states
- Gamified completion messages

==================================================
TESTIMONIAL MANAGEMENT
==================================================

User should have an Inbox.

For every testimonial:

Display:

- Customer information
- Submitted testimonial
- Rating
- Submission date

Actions:

- Favorite
- Wall of Love
- Edit
- Delete
- Hide
- Publish
- Unpublish

Favorite testimonials should appear first.

Wall of Love testimonials should be specially highlighted.

==================================================
EMBED SYSTEM
==================================================

User should generate embeddable widgets.

Possible layouts:

- Masonry Grid
- Carousel
- List
- Card Layout

Customization options:

- Dark Mode
- Background Color
- Animations
- Typography
- Card Style
- Border Radius

Live Preview should update automatically.

Generated Output:

- JavaScript Embed
- iFrame Embed

Embeds should work on any website.

==================================================
DASHBOARD
==================================================

Dashboard should include:

Overview Statistics:

- Total Testimonials
- Total Customers
- Total Spaces
- Published Testimonials

Analytics:

- Collection Trend
- Daily Submissions
- Weekly Submissions
- Monthly Submissions

Visual Charts:

- Timeline Chart
- Growth Chart

Provide recommendations for additional metrics.

==================================================
PRICING MODEL
==================================================

Free Plan

Limits:

- 3 Spaces
- 100 Testimonials per Space

Paid Plan

Price:

999

(for now assume monthly subscription)

Limits:

- 25 Spaces
- 1000 Testimonials per Space

Only a single paid plan exists for MVP.

==================================================
BILLING
==================================================

Stripe Integration Required.

Flow:

1. User clicks Upgrade.
2. User redirected to Stripe Checkout.
3. User completes payment.
4. Stripe Webhook updates subscription.
5. User returns to application.
6. Dashboard reflects upgraded plan.

Billing Page should show:

- Current Plan
- Available Plans
- Upgrade Button
- Subscription Status
- Renewal Information

==================================================
DELIVERABLES
==================================================

Generate the following documents.

1. Executive Summary

2. Product Vision

3. Problem Statement

4. Target Audience

5. User Personas

6. Feature Breakdown

7. Functional Requirements

8. Non-Functional Requirements

9. Business Rules

10. User Stories

11. Acceptance Criteria

12. Site Map

13. Information Architecture

14. User Flows

15. Dashboard Requirements

16. Testimonial Management Requirements

17. Widget & Embed Requirements

18. Stripe Integration Requirements

19. Subscription Management Requirements

20. Notifications & Emails

21. Security Requirements

22. Role and Permission Model

23. Database Design

Provide:
- Entities
- Relationships
- ER Diagram (Mermaid)

24. API Design

Provide:
- Main REST endpoints
- Request/Response samples

25. System Architecture

Provide:
- Frontend
- Backend
- Database
- Storage
- Caching
- Third-party integrations

26. MVP Definition

Clearly identify:

- Must Have
- Should Have
- Nice To Have

27. Development Roadmap

Phase 1:
MVP

Phase 2:
Growth Features

Phase 3:
Scale Features

28. Risks and Assumptions

29. Suggested Technology Stack

Recommend:

- Frontend
- Backend
- Database
- Authentication
- Cloud Hosting
- Storage
- Analytics

30. Future Enhancements

Suggest features inspired by:

- Testimonial.to
- Senja
- Famewall
- Trustpilot
- Google Reviews

==================================================
OUTPUT REQUIREMENTS
==================================================

Produce a professional software specification document suitable for:

- Product Planning
- Startup Validation
- UI/UX Design
- Development Estimation
- Architecture Design
- MVP Scoping

Use:

- Markdown
- Tables
- Mermaid Diagrams
- User Flow Diagrams
- Entity Relationship Diagrams

Do not write implementation code.

Think like a SaaS architect, startup CTO, and product manager designing a commercial product that will eventually serve thousands of customers.