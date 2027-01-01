"""The legal pages' text (Terms and Conditions), kept as translatable strings so each page reads in the visitor's language."""
from datetime import date
from django.utils.translation import gettext_lazy as _

TERMS_EFFECTIVE = date(2026, 11, 28)

P, UL = "p", "ul"

TERMS = [
    ("acceptance", _("Acceptance of Terms"), [
        (P, _("By registering, signing in, or using Sakinah, you confirm that you have read, understood and agreed to these Terms and Conditions, our Privacy Policy and Community Guidelines.")),
        (P, _("If you do not agree with these terms, you must not use the platform."))]),
    ("purpose", _("Purpose of Sakinah"), [
        (P, _("Sakinah is an online matrimonial platform designed to help individuals find suitable marriage partners with sincere intentions, respect, dignity and religious values.")),
        (P, _("The platform is intended for people seeking meaningful introductions for marriage, not casual dating, entertainment or inappropriate relationships."))]),
    ("eligibility", _("Eligibility and Age Requirement"), [
        (P, _("To register on Sakinah, you must:")),
        (UL, [_("Be at least 18 years old."), _("Have the legal capacity to use the platform."), _("Provide genuine and accurate personal information."),
              _("Have sincere intentions of seeking marriage."), _("Agree to respect other members and the values of the platform.")])]),
    ("account", _("Account Registration and Security"), [
        (P, _("Every member is responsible for:")),
        (UL, [_("Providing accurate registration information."), _("Keeping login credentials confidential."), _("Not sharing their account with another person."),
              _("Not creating fake, duplicate or misleading accounts."), _("Informing Sakinah of any suspected unauthorised access.")]),
        (P, _("Sakinah reserves the right to review, suspend or terminate accounts that violate these conditions."))]),
    ("honesty", _("Honesty and Profile Information"), [
        (P, _("Members must provide truthful information regarding:")),
        (UL, [_("Full name and age."), _("Marital status."), _("Education and occupation."), _("Location and background."), _("Marriage intentions."),
              _("Personal and family information.")]),
        (P, _("Providing false information or impersonating another person is prohibited."))]),
    ("conduct", _("Respectful Communication and Values"), [
        (P, _("All members must:")),
        (UL, [_("Communicate respectfully and responsibly."), _("Maintain respectful conduct aligned with your faith and values."), _("Avoid sexual, abusive or inappropriate messages."),
              _("Respect the decisions and boundaries of other members."), _("Avoid pressuring anyone into accepting a marriage proposal."),
              _("Consider involving a Wali or trusted family member in the marriage process.")]),
        (P, _("Harassment, intimidation, discrimination and inappropriate behaviour are prohibited."))]),
    ("privacy", _("Privacy and Confidentiality"), [
        (P, _("Members agree not to:")),
        (UL, [_("Share another member's photographs or personal information without permission."), _("Distribute private messages or conversations."),
              _("Use another member's contact information for unauthorised purposes."), _("Publish screenshots of private profiles without consent.")]),
        (P, _("Sakinah will handle personal information in accordance with its Privacy Policy and applicable data protection laws."))]),
    ("verification", _("Profile Verification and Matching"), [
        (P, _("Sakinah may review profiles and conduct verification procedures to improve platform safety.")),
        (P, _("However, profile approval or verification does not constitute an absolute guarantee of a member's identity, marital status, character, background or intentions.")),
        (P, _("Members are encouraged to undertake independent verification before making important personal or marriage decisions."))]),
    ("prohibited", _("Prohibited Activities"), [
        (P, _("The following activities are strictly prohibited:")),
        (UL, [_("Fraudulent activities and financial scams."), _("Requesting money or financial assistance through deception."), _("Harassment or stalking."),
              _("Creating fake profiles."), _("Sharing inappropriate or offensive content."), _("Using the platform for commercial solicitation without authorisation."),
              _("Threatening or abusing other members."), _("Misusing members' personal information.")])]),
    ("reporting", _("Reporting and Blocking"), [
        (P, _("Members have the right to report suspicious profiles, inappropriate messages and misconduct.")),
        (P, _("Sakinah may investigate reported incidents and take appropriate action, including warnings, suspension or permanent account termination.")),
        (P, _("Members may also block other members to prevent unwanted interactions."))]),
    ("termination", _("Account Suspension and Termination"), [
        (P, _("Sakinah reserves the right to restrict, suspend or terminate accounts where members:")),
        (UL, [_("Violate these Terms and Conditions."), _("Provide misleading information."), _("Engage in fraudulent activities."),
              _("Threaten the safety or privacy of other members."), _("Misuse the platform.")]),
        (P, _("Members may request account closure or deletion in accordance with the Privacy Policy."))]),
    ("no-guarantee", _("No Guarantee of Marriage"), [
        (P, _("Sakinah provides a platform for matrimonial introductions and compatibility discovery.")),
        (P, _("Sakinah does not guarantee that any member will find a suitable partner, enter into a marriage or achieve a particular relationship outcome.")),
        (P, _("The final decision to proceed with marriage rests entirely with the individuals concerned."))]),
    ("liability", _("Limitation of Responsibility"), [
        (P, _("Sakinah is not responsible for personal decisions, representations or agreements made between members outside the platform.")),
        (P, _("Members are responsible for their own interactions, verification and safety when communicating or meeting other members.")),
        (P, _("Nothing in these terms excludes responsibilities that cannot legally be excluded under applicable law."))]),
    ("changes", _("Changes to Terms and Conditions"), [
        (P, _("Sakinah reserves the right to update these Terms and Conditions when necessary.")),
        (P, _("Members will be notified of significant changes where appropriate. Continued use of the platform after changes take effect constitutes acceptance of the revised terms, subject to applicable law."))]),
    ("law", _("Governing Law"), [
        (P, _("These Terms and Conditions shall be governed by the applicable laws of the United Republic of Tanzania.")),
        (P, _("Any disputes shall be handled through the appropriate legal procedures in Tanzania."))]),
    ("contact", _("Contact and Support"), [
        (P, _("For questions, complaints or assistance concerning these Terms and Conditions, please contact the Sakinah administration through the official website or our Help Centre."))]),
]

H, OL = "h", "ol"
PRIVACY_EFFECTIVE = date(2026, 11, 28)

PRIVACY = [
    ("introduction", _("Introduction"), [
        (P, _("Welcome to Sakinah.")),
        (P, _("Sakinah is an online matrimonial platform dedicated to helping individuals find suitable marriage partners through meaningful introductions, mutual understanding, trust and respect.")),
        (P, _("We value your privacy and are committed to protecting your personal information. This Privacy Policy explains how we collect, use, store, process, share and protect your information when you visit or use our website and services.")),
        (P, _("By registering or using Sakinah, you acknowledge that you have read this Privacy Policy."))]),
    ("collect", _("Information We Collect"), [
        (P, _("When you register and use Sakinah, we may collect the following information:")),
        (H, _("Personal Identification Information")),
        (UL, [_("Full name."), _("Date of birth and age."), _("Gender."), _("Nationality."), _("Profile photograph."), _("Email address."), _("Mobile phone number.")]),
        (H, _("Matrimonial and Personal Information")),
        (UL, [_("Marital status."), _("Number of children, where voluntarily provided."), _("Marriage intentions."), _("Preferred partner characteristics."),
              _("Religious information, where voluntarily provided."), _("Personal interests and lifestyle preferences.")]),
        (H, _("Educational and Professional Information")),
        (UL, [_("Education level."), _("Occupation."), _("Employment information."), _("Professional background.")]),
        (H, _("Location Information")),
        (UL, [_("Country."), _("Region and city."), _("General residential location.")]),
        (H, _("Technical Information")),
        (UL, [_("IP address."), _("Browser type."), _("Device information."), _("Login history."), _("Website usage and activity."), _("Cookies and related technologies.")]),
        (P, _("We aim to collect only information that is relevant and necessary for providing our services."))]),
    ("use", _("How We Use Your Information"), [
        (P, _("Sakinah may use your information to:")),
        (OL, [_("Create and manage member accounts."), _("Build and display member profiles according to privacy settings."), _("Recommend potential marriage partners."),
              _("Facilitate communication between members."), _("Verify account information where necessary."), _("Improve matching services and platform functionality."),
              _("Prevent fraud, impersonation and misuse."), _("Respond to customer enquiries and complaints."), _("Send account notifications and service updates."),
              _("Meet applicable legal and regulatory obligations.")]),
        (P, _("We will not use your personal information for unrelated purposes without an appropriate legal basis."))]),
    ("visibility", _("Profile Visibility and Information Sharing"), [
        (P, _("Sakinah understands that matrimonial information is personal and confidential.")),
        (P, _("Accordingly:")),
        (UL, [_("Members' profiles may be displayed to other registered members according to their privacy settings."),
              _("Contact information will not automatically be made publicly available."), _("Private messages are intended only for the participants involved."),
              _("Members should not disclose another member's information without permission."),
              _("Sakinah will not sell members' personal information to third parties for their independent marketing purposes.")]),
        (P, _("We may disclose information to authorised service providers, regulators or other parties where necessary and legally permitted."))]),
    ("sensitive", _("Sensitive Personal Information"), [
        (P, _("Certain information collected through a matrimonial platform may be sensitive, including religious beliefs, marital status, family information and other personal details.")),
        (P, _("Sakinah will apply appropriate safeguards when handling such information.")),
        (P, _("Where consent is required, we will obtain it before processing the relevant information.")),
        (P, _("Members are encouraged not to disclose unnecessary sensitive information in public profile descriptions or private communications."))]),
    ("security", _("Data Security"), [
        (P, _("We take reasonable technical and organisational measures to protect members' information against:")),
        (UL, [_("Unauthorised access."), _("Loss or destruction."), _("Unlawful disclosure."), _("Alteration or misuse."), _("Fraudulent activities.")]),
        (P, _("Security measures may include password protection, access restrictions, secure connections, system monitoring and authorised administrative controls.")),
        (P, _("However, no internet-based system can guarantee absolute security."))]),
    ("retention", _("Data Retention"), [
        (P, _("We retain personal information only for as long as necessary to:")),
        (UL, [_("Provide Sakinah services."), _("Maintain membership records."), _("Resolve complaints and disputes."), _("Meet applicable legal obligations."),
              _("Protect the security and integrity of the platform.")]),
        (P, _("When information is no longer required, it will be securely deleted, anonymised or otherwise handled in accordance with applicable laws."))]),
    ("cookies", _("Cookies and Tracking Technologies"), [
        (P, _("Sakinah may use cookies and similar technologies to:")),
        (UL, [_("Remember login sessions."), _("Improve website performance."), _("Understand website usage."), _("Enhance user experience."), _("Maintain security.")]),
        (P, _("Members may manage cookies through their browser settings. Disabling certain cookies may affect some website functions."))]),
    ("third-parties", _("Third-Party Service Providers"), [
        (P, _("Sakinah may use trusted third-party providers for services such as:")),
        (UL, [_("Website hosting."), _("Email communication."), _("SMS notifications."), _("Payment processing."), _("Website analytics."), _("Security and technical support.")]),
        (P, _("Such providers may process information on behalf of Sakinah under appropriate contractual and legal safeguards.")),
        (P, _("Sakinah is not responsible for the independent privacy practices of external websites or services. Members should review their respective privacy policies."))]),
    ("transfers", _("International Data Transfers"), [
        (P, _("Some service providers may operate outside Tanzania.")),
        (P, _("Where personal information is transferred or processed outside Tanzania, Sakinah will take the required legal steps and apply appropriate safeguards in accordance with applicable data protection laws."))]),
    ("rights", _("Your Privacy Rights"), [
        (P, _("Subject to applicable laws, members may have the right to:")),
        (OL, [_("Request access to their personal information."), _("Request correction of inaccurate information."),
              _("Request deletion of personal information where legally permitted."), _("Withdraw consent where processing is based on consent."),
              _("Object to certain forms of processing."), _("Request information about how their data is used."),
              _("Lodge a complaint with the relevant data protection authority.")]),
        (P, _("Requests may be submitted through Sakinah's official website."))]),
    ("deletion", _("Account Deletion"), [
        (P, _("Members may request the closure or deletion of their accounts.")),
        (P, _("Upon receiving a valid request, Sakinah will assess and process it in accordance with applicable laws.")),
        (P, _("Some information may need to be retained for legal, regulatory, security or dispute-resolution purposes.")),
        (P, _("Deleting an account may result in the loss of profile information, matches, messages and membership-related services."))]),
    ("children", _("Children's Privacy"), [
        (P, _("Sakinah is exclusively intended for adults aged 18 years and above.")),
        (P, _("We do not knowingly permit individuals under 18 years of age to register or use the platform.")),
        (P, _("If we discover that an underage person has registered, we may suspend the account and take appropriate steps concerning the associated information."))]),
    ("marketing", _("Direct Marketing and Communication"), [
        (P, _("Sakinah may send essential communications relating to:")),
        (UL, [_("Account registration."), _("Account verification."), _("Security notifications."), _("Membership updates."), _("Service announcements.")]),
        (P, _("Promotional messages will be handled in accordance with applicable consent and communication requirements.")),
        (P, _("Members may opt out of promotional communications where applicable."))]),
    ("policy-changes", _("Changes to This Privacy Policy"), [
        (P, _("Sakinah may update this Privacy Policy to reflect changes in its services, technology or applicable laws.")),
        (P, _("Where significant changes are made, members will be notified through appropriate communication channels.")),
        (P, _("The updated policy will be published on www.sakinah.co.tz."))]),
    ("compliance", _("Legal and Regulatory Compliance"), [
        (P, _("Sakinah aims to comply with applicable personal data protection and privacy laws of the United Republic of Tanzania, including:")),
        (UL, [_("The Personal Data Protection Act, 2022 (Chapter 44).")]),
        (P, _("We recognise the importance of responsible data collection, processing, storage, disclosure and protection."))]),
    ("contact", _("Contact Us"), [
        (P, _("For privacy questions, requests, complaints or concerns about the handling of your personal information, please contact the Sakinah Administration through the official website or our Help Centre."))]),
]

WARN = "warn"
SAFETY_EFFECTIVE = date(2026, 11, 28)

SAFETY = [
    ("commitment", _("Our Safety Commitment"), [
        (P, _("Sakinah is committed to:")),
        (UL, [_("Promoting genuine matrimonial intentions."), _("Protecting members from harassment and abuse."), _("Encouraging honesty and responsible communication."),
              _("Protecting personal and private information."), _("Taking action against fraudulent accounts."), _("Providing channels for reporting suspicious activities."),
              _("Promoting respect, dignity and faith and religious values.")])]),
    ("personal-info", _("Protect Your Personal Information"), [
        (P, _("Your personal information should remain private and protected.")),
        (P, _("We recommend that you:")),
        (UL, [_("Avoid sharing your home address with strangers."), _("Do not disclose bank account details, passwords or PINs."),
              _("Avoid sharing identity documents through private messages."), _("Keep your workplace and daily routines confidential."),
              _("Be careful when sharing personal photographs."), _("Use available privacy settings to control profile visibility."),
              _("Never share your account password or verification codes with another member.")])]),
    ("scams", _("Beware of Romance Scams"), [
        (P, _("Fraudsters may create fake matrimonial profiles to gain trust and exploit members financially.")),
        (P, _("Watch out for people who:")),
        (UL, [_("Ask for money shortly after meeting online."), _("Claim to have urgent medical or family emergencies."),
              _("Request financial assistance for travel or marriage arrangements."), _("Introduce suspicious investment opportunities."),
              _("Ask for bank details, mobile money PINs or passwords."), _("Promise marriage in exchange for financial support.")]),
        (WARN, _("Never send money to someone simply because they claim to love you or intend to marry you."))]),
    ("fake-profiles", _("Identify Fake Profiles"), [
        (P, _("Be cautious when interacting with profiles that:")),
        (UL, [_("Use photographs that may belong to someone else."), _("Provide inconsistent personal information."), _("Refuse reasonable identity verification."),
              _("Avoid genuine conversations or video communication."), _("Make unrealistic claims about their background."),
              _("Pressure you to make quick marriage decisions.")]),
        (P, _("Remember that a verified photograph does not automatically prove someone's identity, marital status or intentions."))]),
    ("communication", _("Safe Communication"), [
        (P, _("Always communicate respectfully.")),
        (P, _("Sakinah does not tolerate:")),
        (UL, [_("Harassment or intimidation."), _("Sexual harassment."), _("Threatening messages."), _("Unwanted explicit photographs."), _("Blackmail or extortion."),
              _("Religious or personal insults."), _("Persistent unwanted communication."), _("Requests for inappropriate content.")]),
        (P, _("You have the right to end any conversation that makes you uncomfortable."))]),
    ("photos", _("Protect Your Photographs"), [
        (P, _("Your photographs are personal.")),
        (P, _("Never feel pressured to share private or intimate photographs.")),
        (P, _("Do not send photographs or videos that could expose you to blackmail, embarrassment or exploitation.")),
        (P, _("Sharing another member's photographs without permission is prohibited."))]),
    ("first-meeting", _("Safe First Meeting"), [
        (P, _("When you decide to meet a potential marriage partner:")),
        (UL, [_("Consider involving your Wali, family member or trusted person."), _("Choose a public and familiar meeting location."),
              _("Inform someone you trust about the meeting."), _("Arrange your own transportation."), _("Keep your phone accessible."),
              _("Do not share your home address unnecessarily."), _("Do not feel obligated to continue the meeting if uncomfortable.")]),
        (P, _("Always prioritise your personal safety."))]),
    ("report", _("Report Suspicious Members"), [
        (P, _("If you encounter a suspicious profile or inappropriate behaviour, report it to Sakinah.")),
        (P, _("You should report:")),
        (UL, [_("Fake accounts."), _("Financial scams."), _("Harassment."), _("Threats and intimidation."), _("Impersonation."), _("Inappropriate content."),
              _("Blackmail and extortion."), _("Attempts to misuse personal information.")]),
        (P, _("Reports will be reviewed by the Sakinah administration and appropriate action may be taken."))]),
    ("block", _("Block and Restrict Members"), [
        (P, _("You have the right to stop unwanted communication.")),
        (P, _("Use the available blocking and restriction features to:")),
        (UL, [_("Prevent unwanted messages."), _("Stop contact from suspicious members."), _("Restrict access to your profile where supported."),
              _("Protect yourself from repeated harassment.")])]),
    ("account-security", _("Account Security"), [
        (P, _("Protect your Sakinah account by:")),
        (UL, [_("Using a strong and unique password."), _("Avoiding shared or public computers for sensitive activities."), _("Logging out after using shared devices."),
              _("Updating your password if you suspect unauthorised access."), _("Enabling additional login security where available.")])]),
    ("abuse", _("If You Experience Abuse or Fraud"), [
        (P, _("If you become a victim of fraud, blackmail or harassment:")),
        (OL, [_("Stop communicating with the suspected offender."), _("Preserve relevant messages, screenshots and transaction records."),
              _("Report the account to Sakinah."), _("Contact your bank or mobile money provider immediately if financial information or money is involved."),
              _("Report criminal conduct to the appropriate Tanzanian authorities."), _("Seek assistance from a trusted family member or relevant support service.")]),
        (WARN, _("If you are in immediate danger, contact the police or appropriate emergency services."))]),
    ("response", _("Our Reporting and Response Process"), [
        (P, _("Sakinah may take the following actions after receiving a report:")),
        (UL, [_("Review the reported profile or communication."), _("Request additional information where necessary."), _("Issue warnings."),
              _("Restrict certain account activities."), _("Temporarily suspend accounts."), _("Permanently terminate accounts."),
              _("Preserve relevant information where legally permitted and necessary."), _("Refer serious matters to the appropriate authorities where required by law.")]),
        (P, _("Sakinah will handle reports as confidentially as reasonably possible."))]),
    ("family", _("Family and Wali Involvement"), [
        (P, _("Sakinah encourages responsible matrimonial introductions.")),
        (P, _("Members are encouraged to involve a Wali, family members or trusted representatives when appropriate.")),
        (P, _("Marriage decisions should be made freely, without threats, manipulation or financial pressure."))]),
    ("principle", _("Our Safety Principle"), [
        (P, _("At Sakinah, we believe that finding a marriage partner should be a process built on:")),
        (UL, [_("Trust."), _("Honesty."), _("Respect."), _("Privacy."), _("Responsibility."), _("Faith and religious values.")]),
        (P, _("Your dignity matters. Your safety matters. Your future matters."))]),
    ("contact", _("Contact the Safety Team"), [
        (P, _("For safety complaints, suspicious profiles, fraud reports or assistance, please contact the Sakinah Administration through the Help Centre: choose \"Complaint\" to report a concern."))]),
]

ADVERTISER_PRIVACY_EFFECTIVE = date(2026, 12, 8)

# The Privacy Policy for Advertisers (businesses, agencies and their representatives), as the client wrote it.
ADVERTISER_PRIVACY = [
    ("introduction", _("Introduction"), [
        (P, _("Sakinah is committed to protecting the privacy and personal information of advertisers who use its advertising and promotional services.")),
        (P, _("This Privacy Policy explains how Sakinah collects, uses, stores, processes, shares and protects information relating to advertisers, business owners, advertising agencies and their authorised representatives.")),
        (P, _("By registering as an advertiser or using Sakinah's advertising services, you acknowledge that you have read and understood this Privacy Policy."))]),
    ("collect", _("Information We Collect"), [
        (P, _("Sakinah may collect the following categories of information:")),
        (H, _("Personal Information")),
        (UL, [_("Full name."), _("Email address."), _("Telephone number, where provided."), _("Business or residential address, where required."),
              _("Identification information where necessary for verification."), _("Account login and authentication information.")]),
        (H, _("Business Information")),
        (UL, [_("Registered business or company name."), _("Business registration number, where applicable."), _("Tax identification details, where required."),
              _("Business address and location."), _("Business website and social media links."), _("Business category and description."),
              _("Relevant licences and permits, where applicable.")]),
        (H, _("Advertising Information")),
        (UL, [_("Advertisement titles and descriptions."), _("Images, videos, banners and promotional materials."), _("Advertising preferences and selected packages."),
              _("Advertising schedules and publication periods."), _("Target audience preferences."), _("Advertisement views, clicks and engagement statistics.")]),
        (H, _("Payment Information")),
        (P, _("Sakinah may collect payment references, transaction identifiers, payment status, amounts and payment dates.")),
        (P, _("Payment card details and other sensitive payment credentials are handled by the relevant payment service providers where applicable.")),
        (H, _("Technical Information")),
        (UL, [_("IP address."), _("Browser and device information."), _("Login dates and account activity."), _("Website usage and advertising performance data."),
              _("Cookies and similar tracking technologies, where applicable.")])]),
    ("how-we-collect", _("How We Collect Information"), [
        (P, _("We may collect information through:")),
        (OL, [_("Advertiser registration forms."), _("Business verification procedures."), _("Advertising submission forms."), _("Payment transactions."),
              _("Communication with our support team."), _("Cookies and website technologies."), _("Approved third-party service providers."),
              _("Information lawfully available from relevant public or official sources.")])]),
    ("use", _("How We Use Advertiser Information"), [
        (P, _("Sakinah may use collected information to:")),
        (UL, [_("Create and manage advertiser accounts."), _("Verify advertiser identity and business details."), _("Review and approve advertisements."),
              _("Publish and manage advertising campaigns."), _("Process advertising payments."), _("Communicate about advertising services."),
              _("Provide advertising performance reports."), _("Prevent fraud, impersonation and misuse."), _("Improve our advertising platform."),
              _("Respond to complaints and enquiries."), _("Comply with legal and regulatory obligations.")])]),
    ("publication", _("Publication of Advertiser Information"), [
        (P, _("Information submitted for advertising purposes may be displayed publicly on Sakinah.")),
        (P, _("Depending on the advertising service selected, published information may include:")),
        (UL, [_("Business or brand name."), _("Advertisement content."), _("Business logo and promotional images."), _("Business location or address."),
              _("Business website and social media links."), _("Contact information specifically approved for public display.")]),
        (P, _("Advertisers should not submit private or confidential information for public publication.")),
        (P, _("Sakinah will not intentionally publish confidential verification documents or private payment credentials as part of an advertisement."))]),
    ("sharing", _("Sharing of Information"), [
        (P, _("Sakinah may share advertiser information with:")),
        (UL, [_("Payment service providers for transaction processing."), _("Technology and hosting providers."), _("Identity and business verification providers."),
              _("Advertising and analytics service providers."), _("Professional advisers where necessary."),
              _("Government authorities and law enforcement agencies where legally required.")]),
        (P, _("Information will only be shared where there is an appropriate lawful basis and subject to applicable privacy and data protection requirements.")),
        (P, _("Sakinah does not sell advertisers' personal information to third parties for their independent marketing purposes."))]),
    ("security", _("Data Security"), [
        (P, _("Sakinah takes reasonable technical and organisational measures to protect advertiser information against:")),
        (UL, [_("Unauthorised access."), _("Accidental loss or destruction."), _("Unlawful disclosure."), _("Alteration or misuse."), _("Fraudulent account access.")]),
        (P, _("Advertisers are responsible for protecting their login credentials and notifying Sakinah if they suspect unauthorised access to their accounts."))]),
    ("retention", _("Data Retention"), [
        (P, _("Sakinah retains advertiser information only for as long as reasonably necessary for the purposes described in this Policy, including account administration, advertising services, legal compliance, dispute resolution and security.")),
        (P, _("Some transaction and business records may be retained for periods required by applicable laws.")),
        (P, _("When information is no longer required, Sakinah will take appropriate steps to securely delete, anonymise or otherwise dispose of it, subject to legal retention obligations."))]),
    ("cookies", _("Cookies and Tracking Technologies"), [
        (P, _("Sakinah may use cookies and similar technologies to:")),
        (UL, [_("Maintain user sessions."), _("Improve website functionality."), _("Remember preferences."), _("Analyse website performance."),
              _("Measure advertising engagement.")]),
        (P, _("Advertisers may manage cookies through their browser settings and any cookie preference tools made available by Sakinah."))]),
    ("third-parties", _("Third-Party Services"), [
        (P, _("Sakinah may integrate with external platforms and service providers, including payment gateways, analytics services, hosting providers and communication platforms.")),
        (P, _("Such providers may process information under their own privacy policies and applicable contractual arrangements.")),
        (P, _("Advertisers are encouraged to review the privacy policies of relevant third-party services."))]),
    ("transfers", _("International Data Transfers"), [
        (P, _("Where advertiser information is transferred or accessed outside Tanzania, Sakinah will take appropriate measures to ensure that such processing complies with applicable data protection laws and any required transfer safeguards."))]),
    ("rights", _("Advertiser Privacy Rights"), [
        (P, _("Subject to applicable laws, advertisers may have the right to:")),
        (UL, [_("Request access to their personal information."), _("Request correction of inaccurate information."),
              _("Request deletion of personal information where legally permissible."), _("Object to or restrict certain processing."),
              _("Withdraw consent where processing is based on consent."), _("Request information about how their data is processed."),
              _("Lodge a complaint with the relevant data protection authority.")]),
        (P, _("Requests may be submitted through Sakinah's official support channels."))]),
    ("marketing", _("Marketing Communications"), [
        (P, _("Sakinah may send advertisers service-related communications concerning account registration, advertisement approvals, payments, renewals, expiry dates and policy updates.")),
        (P, _("Promotional communications will be handled in accordance with applicable laws and consent or opt-out requirements.")),
        (P, _("Advertisers may unsubscribe from promotional communications where applicable. Essential service and security notifications may still be sent."))]),
    ("children", _("Children's Information"), [
        (P, _("Sakinah's advertising services are not intended to encourage the collection of personal information from children.")),
        (P, _("Advertisers must not submit advertisements that exploit children or unlawfully use children's photographs or personal information."))]),
    ("policy-changes", _("Changes to This Privacy Policy"), [
        (P, _("Sakinah may update this Privacy Policy from time to time to reflect changes in our services, technology, business practices or applicable laws.")),
        (P, _("Updated versions will be published on the Sakinah website with the relevant effective date."))]),
    ("contact", _("Contact Us"), [
        (P, _("For privacy-related enquiries, requests or complaints, advertisers may contact:")),
        (H, _("Sakinah – Privacy and Data Protection Support")),
        (UL, [_("Website: www.sakinah.co.tz"), _("Email: support@sakinah.co.tz")]),
        (P, _("Please include sufficient information to help us identify your account and respond to your request. Do not send passwords or full payment card details."))]),
    ("governing-law", _("Governing Law"), [
        (P, _("This Privacy Policy shall be interpreted in accordance with the applicable laws of the United Republic of Tanzania, including the Personal Data Protection Act, 2022, and its applicable regulations."))]),
]
