export function validate(config) {
    if (!config || typeof config.movePanel !== 'boolean' || !config.apps ||
        typeof config.apps !== 'object' || Array.isArray(config.apps) ||
        (config.connector !== null &&
            (typeof config.connector !== 'string' || !config.connector.trim())))
        throw new Error('Invalid desktop layout');
    const seen = new Set();
    for (const [key, rule] of Object.entries(config.apps)) {
        if (!/^[a-z][a-z0-9-]*$/.test(key) ||
            !Number.isInteger(rule?.workspace) || rule.workspace < 1 ||
            !['left', 'right', 'maximized'].includes(rule.position) ||
            !Array.isArray(rule.ids) || !rule.ids.length ||
            !rule.ids.every(id => typeof id === 'string' && /^[^/]+\.desktop$/.test(id)) ||
            !Array.isArray(rule.classes) ||
            !rule.classes.every(name => typeof name === 'string' && name.trim()))
            throw new Error('Invalid application rule');
        for (const id of [...rule.ids, ...rule.classes]) {
            if (seen.has(id.toLowerCase()))
                throw new Error('Duplicate application identifier');
            seen.add(id.toLowerCase());
        }
    }
    return config;
}

export function selectMonitor(layout, connector, manager) {
    const secondary = layout.monitors.filter(m => m.index !== layout.primaryIndex);
    if (connector === null)
        return secondary.length === 1 ? secondary[0] : null;
    const index = manager.get_monitor_for_connector(connector);
    return secondary.find(m => m.index === index) ?? null;
}

export function frameFor(area, position) {
    const half = Math.floor(area.width / 2);
    const x = position === 'right' ? half : 0;
    const width = position === 'left' ? half : area.width - x;
    return {x: area.x + x, y: area.y, width, height: area.height};
}

export function identify(rules, id, classes) {
    const entries = Object.entries(rules);
    const exact = entries.find(([, rule]) => rule.ids.includes(id));
    if (exact)
        return exact[0];
    const normalized = classes.filter(Boolean).map(s => s.toLowerCase());
    return entries.find(([, rule]) =>
        rule.classes.some(name => normalized.includes(name.toLowerCase())))?.[0] ?? null;
}
