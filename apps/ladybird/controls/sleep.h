#pragma once

#include "pressure.h"
#include <QApplication>
#include <QElapsedTimer>
#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLayout>
#include <QMenu>
#include <QPainter>
#include <QPointer>
#include <QSettings>
#include <QStackedWidget>
#include <QStandardPaths>
#include <QTabBar>
#include <QTimer>
#include <QToolButton>

namespace Rose {
inline Pressure sample(Pressure previous) {
    QFile info("/proc/meminfo");
    if (!info.open(QIODevice::ReadOnly)) return Pressure::Normal;
    qint64 total = -1, available = -1;
    for (;;) {
        const auto line = info.readLine();
        if (line.isEmpty()) break;
        if (line.startsWith("MemTotal:") || line.startsWith("MemAvailable:")) {
            bool ok;
            const auto value = line.simplified().split(' ').value(1).toLongLong(&ok);
            if (!ok) return Pressure::Normal;
            (line.startsWith("MemTotal:") ? total : available) = value;
            if (total >= 0 && available >= 0) break;
        }
    }
    return pressure(previous, available, total);
}

inline bool temporaryProfile() {
    return QCoreApplication::arguments().contains("--temporary-profile");
}

inline QStringList profileArguments() {
    const auto args = QCoreApplication::arguments();
    for (int i = 1; i < args.size() && args[i] != "--"; ++i) {
        const auto &arg = args[i];
        if ((arg == "--profile" || arg == "--profile-path") && i + 1 < args.size())
            return {arg, args[i + 1]};
        if (arg.startsWith("--profile=") || arg.startsWith("--profile-path="))
            return {arg.section('=', 0, 0), arg.section('=', 1)};
    }
    return {};
}

inline int nativeMinutes() {
    if (temporaryProfile()) return 0;
    const auto profile = profileArguments();
    auto directory = QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation)
        + "/Ladybird/Profiles/" + (profile.isEmpty() ? QString("default") : profile.last());
    if (!profile.isEmpty() && profile.first() == "--profile-path")
        directory = profile.last() + "/config";
    QFile file(directory + "/Settings.json");
    if (!file.open(QIODevice::ReadOnly)) return 0;
    return QJsonDocument::fromJson(file.readAll()).object()["tabs"].toObject()
        ["discardHiddenTabsAfterMinutes"].toInt(0);
}

inline QMenu *nativeMenu(QWidget *page) {
    if (!page || !page->inherits("Ladybird::Tab")) return nullptr;
    for (auto *menu : page->findChildren<QMenu *>(Qt::FindDirectChildrenOnly))
        if (menu->title() == "Context menu") return menu;
    return nullptr;
}

// Ladybird dims the icon and draws its own outer ring. Keep the site's icon
// in the lower corner, including when the vertical strip hides tab titles.
inline QIcon moon(const QIcon &site, bool dark) {
    QPixmap pixels(32,32);
    pixels.fill(Qt::transparent);
    QPainter p(&pixels);
    p.setRenderHint(QPainter::Antialiasing);
    p.setPen(Qt::NoPen);
    p.setBrush(QColor::fromRgb(dark ? 0xf6c177 : 0x905328));
    p.drawEllipse(QRectF(1,1,26,26));
    p.setCompositionMode(QPainter::CompositionMode_Clear);
    p.drawEllipse(QRectF(10,-3,24,24));
    p.setCompositionMode(QPainter::CompositionMode_SourceOver);
    p.setBrush(QColor::fromRgb(dark ? 0xc4a7e7 : 0x6d4d98));
    p.drawPolygon(QPolygonF{{23,1},{25,6},{30,8},{25,10},{23,15},{21,10},{16,8},{21,6}});
    if (!site.isNull()) site.paint(&p, QRect(16,16,16,16));
    p.end();
    return QIcon(pixels);
}

class Sleep final : public QObject {
    struct Strip {
        QPointer<QTabBar> bar;
        QPointer<QStackedWidget> stack;
        bool valid() const {
            return bar && stack && stack->count() == bar->count()
                && stack->currentIndex() == bar->currentIndex();
        }
    };
    struct State {
        qint64 hidden = -1, lastTry = -1;
        QString title;
        QIcon original, marker;
    };
    QList<Strip> strips;
    QHash<QWidget*,State> states;
    QElapsedTimer clock;
    QTimer tick;
    Pressure level = Pressure::Normal;
    bool pending = false;
    qint64 lastMedia = -90000;
    QSettings options{QSettings::IniFormat,QSettings::UserScope,"ladybird-rose","controls"};
    bool enabled = options.value("adaptive",true).toBool();

    void schedule() {
        if (pending) return;
        pending = true;
        QTimer::singleShot(0,this,[this]{pending=false; sync();});
    }

    bool eventFilter(QObject *, QEvent *event) override {
        if (event->type() == QEvent::ChildAdded || event->type() == QEvent::ChildRemoved)
            schedule();
        return false;
    }

    // A discarded tab is replaced with an empty Tab. Loading adds its view
    // again. Follow the actual widget, never the index captured by a menu.
    void sync() {
        strips.removeIf([](const Strip &s){return !s.bar || !s.stack;});
        const auto now = clock.elapsed();
        bool background = false;
        for (const auto &strip : strips) {
            if (!strip.valid()) continue;
            const auto &[bar, stack] = strip;
            for (int i=0; i<stack->count(); ++i) {
                auto *page = stack->widget(i);
                if (!page->inherits("Ladybird::Tab") || !page->layout()) continue;
                if (!states.contains(page)) {
                    page->installEventFilter(this);
                    connect(page,&QObject::destroyed,this,[this,page]{states.remove(page);});
                }
                auto &state = states[page];
                const bool asleep = page->layout()->count()==0 && i!=stack->currentIndex();
                if (asleep && (state.marker.isNull() || bar->tabIcon(i).cacheKey()!=state.marker.cacheKey())) {
                    state.original = bar->tabIcon(i);
                    state.marker = moon(state.original,bar->palette().window().color().lightness()<128);
                    bar->setTabIcon(i,state.marker);
                } else if (!asleep && !state.marker.isNull()) {
                    if (bar->tabIcon(i).cacheKey()==state.marker.cacheKey()) bar->setTabIcon(i,state.original);
                    state.marker = state.original = QIcon();
                }
                if (asleep || i==stack->currentIndex()) {
                    state.hidden = state.lastTry = -1;
                } else {
                    background = true;
                    if (state.hidden<0 || state.title!=bar->tabText(i)) {
                        state.hidden = now;
                        state.title = bar->tabText(i);
                    }
                }
            }
        }
        if (background && enabled && !temporaryProfile()) {
            if (!tick.isActive()) tick.start();
        } else {
            tick.stop();
            level = Pressure::Normal;
        }
    }

    // A user-requested unload has fewer media guards than an automatic one.
    // Pause across all windows during playback, capture or location use.
    bool busy() const {
        for (auto *w : QApplication::topLevelWidgets()) {

            if (w->inherits("Ladybird::BrowserWindow")) {
                if (w->findChild<QWidget*>("LadybirdAudioState") ||
                    w->findChild<QWidget*>("LadybirdTabCamera") ||
                    w->findChild<QWidget*>("LadybirdTabMicrophone")) return true;
                for (auto *chip : w->findChildren<QToolButton*>("LadybirdInUseChip"))
                    if (!chip->isHidden()) return true;
            } else if (w->isVisible() && w->windowType()!=Qt::ToolTip) return true;
        }
        return false;
    }

    void check() {
        const auto previous = level;
        level = sample(previous);
        const auto now = clock.elapsed();
        // Remember changes during normal operation too, so entering the low
        // tier doesn't restart the clock for an already idle background page.
        for (const auto &s : strips) {
            if (!s.valid()) continue;
            for (int i=0; i<s.bar->count(); ++i) {
                auto it=states.find(s.stack->widget(i));
                if (it!=states.end() && it->hidden>=0 && it->title!=s.bar->tabText(i)) {
                    it->title=s.bar->tabText(i);
                    it->hidden=now;
                }
            }
        }
        if (level==Pressure::Normal || level!=previous) return;
        if (QApplication::activeModalWidget() || QApplication::activePopupWidget()
            || QApplication::mouseButtons()!=Qt::NoButton) return;
        if (busy()) { lastMedia=now; return; }
        if (now-lastMedia<90000) return;

        // Try at most one candidate per tick. Give other tabs a turn if the
        // oldest has edits or shares a renderer. Keep the native policy intact.
        QPointer<QWidget> candidate;
        QPointer<QStackedWidget> owner;
        qint64 oldest = now, firstTry = now;
        for (const auto &s : strips) {
            if (!s.valid()) continue;
            for (int i=0; i<s.bar->count(); ++i) {
                auto *page = s.stack->widget(i);
                if (i==s.stack->currentIndex() || !states.contains(page)) continue;
                auto &state = states[page];
                if (state.hidden<0 || !state.marker.isNull()) continue;
                if (now-state.hidden < adaptiveLimit(level)*60000LL) continue;
                if (state.lastTry>=0 && now-state.lastTry<120000) continue;
                if (state.lastTry>firstTry || (state.lastTry==firstTry && state.hidden>=oldest)) continue;
                firstTry=state.lastTry;
                candidate=page;
                owner=s.stack;
                oldest=state.hidden;
            }
        }
        if (!candidate) return;
        const int native = nativeMinutes();
        if (minutes(level,native)>=native) return;
        states[candidate].lastTry=now;
        auto *menu = nativeMenu(candidate);
        if (!menu || menu->isVisible()) return;
        // Ask Ladybird for fresh eligibility, without displaying the menu.
        // A group has a different action label. Never auto-trigger that action.
        QPointer<QMenu> guard(menu);
        menu->aboutToShow();
        if (!guard || !candidate || !owner || owner->indexOf(candidate)<0 ||
            owner->currentWidget()==candidate || candidate->isVisible()) return;
        for (auto *action : menu->actions()) {
            if (action->parent()==candidate && action->text()=="&Unload Tab" &&
                action->isEnabled() && action->isVisible()) {
                action->trigger();
                return;
            }
        }
    }

public:
    Sleep() {
        clock.start();
        tick.setInterval(30000);
        tick.setTimerType(Qt::VeryCoarseTimer);
        connect(&tick,&QTimer::timeout,this,&Sleep::check);
    }

    bool hasNativeMenu(QWidget *window) const {
        for (const auto &strip : strips) {
            if (!strip.valid() || strip.bar->window() != window) continue;
            if (auto *page = strip.stack->currentWidget()) {
                auto *menu = nativeMenu(page);
                if (!menu) continue;
                for (auto *action : menu->actions())
                    if (action->parent() == page && action->text() == "&Unload Tab") return true;
            }
        }
        return false;
    }

    bool attach(QTabBar *bar) {
        if (!bar->inherits("Ladybird::TabBar")) return false;
        for (const auto &s : strips) if (s.bar==bar) return true;
        auto *container=bar->parentWidget();
        while (container && !container->inherits("Ladybird::TabWidget"))
            container=container->parentWidget();
        if (!container) return false;
        auto *stack=container->findChild<QStackedWidget*>();
        if (!stack) return false;
        strips.append({bar,stack});
        connect(stack,&QStackedWidget::widgetRemoved,this,&Sleep::schedule);
#if QT_VERSION >= QT_VERSION_CHECK(6,9,0)
        connect(stack,&QStackedWidget::widgetAdded,this,&Sleep::schedule);
#else
        stack->installEventFilter(this);
#endif
        connect(stack,&QStackedWidget::currentChanged,this,&Sleep::schedule);
        connect(bar,&QTabBar::tabMoved,this,&Sleep::schedule);
        connect(bar,&QObject::destroyed,this,&Sleep::schedule);
        schedule();
        return true;
    }

    void addOption(QMenu *menu) {
        auto *option=menu->addAction("Hibernasi adaptif");
        option->setCheckable(true);
        connect(menu,&QMenu::aboutToShow,this,[this,option] {
            option->setChecked(enabled);
            const int native=nativeMinutes();
            option->setEnabled(native>0);
            option->setText(native>0 ? QString("Hibernasi adaptif · %1 menit")
                .arg(enabled ? minutes(sample(level),native) : native) : "Hibernasi adaptif tidak tersedia");
        });
        connect(option,&QAction::triggered,this,[this](bool on) {
            enabled=on;
            options.setValue("adaptive",on);
            schedule();
        });
    }
};
}
