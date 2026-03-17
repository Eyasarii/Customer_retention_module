{
    'name': 'Customer Retention',
    'version': '17.0.1.0.0',
    'category': 'Sales',
    'summary': 'Module de fidélisation et rétention client proactive',
    'description': """
        Customer Retention - Fidélisation Client Proactive
        ==================================================

        Ce module transforme la gestion client en rendant l'entreprise proactive :

        🌡️ **Température en Temps Réel**
        - Score de rétention calculé automatiquement (0-100)
        - Basé sur : fréquence de commandes, paiements, CRM, chiffre d'affaires

        🚨 **Alertes Automatiques (Smart Alerts)**
        - Email hebdomadaire au responsable des ventes
        - Création automatique d'activités "Appel de courtoisie"

        📊 **Dashboard de Crise (Kanban)**
        - 🔴 Urgence Absolue (Score < 20)
        - 🟠 À Surveiller (Score 20-50)
        - 🟡 Stable (Score 50-80)
        - 🟢 Ambassadeur (Score > 80)

        🔗 **Intégration avec les modules existants**
        - Ventes (sale) : Fréquence et volume de commandes
        - Comptabilité (account) : Comportement de paiement
        - CRM (crm) : Opportunités et engagement
    """,
    'author': 'Votre Entreprise',
    'website': '',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'contacts',
        'sale',
        'account',
        'crm',
        'mail',
    ],
    'data': [
        'data/mail_template_data.xml',
        'data/cron_data.xml',
        # partner extension & dashboards
        'views/res_partner_views.xml',
        # custom dashboard definition
        'views/retention_dashboard_views.xml',
        # scores and alerts views and actions
        'views/retention_score_views.xml',
        'views/retention_alert_views.xml',
        'views/client_product_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}