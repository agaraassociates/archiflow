export function mapCompanySettings(settings) {
    if (!settings) {
        return null;
    }

    return {
        studioName: settings.name ?? "",
        email: settings.email ?? "",
        phone: settings.phone ?? "",
    };
}

export function mapCompanySettingsToApi({ studioName, email, phone }) {
    return {
        name: studioName,
        email,
        phone,
    };
}
