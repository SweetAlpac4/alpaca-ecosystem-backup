// Ladybird's existing Qt buttons keep their native actions and accessibility.
#include <QApplication>
#include <QDir>
#include <QFileInfo>
#include <QGenericPlugin>
#include <QHBoxLayout>
#include <QLabel>
#include <QMenu>
#include <QMessageBox>
#include <QPainter>
#include <QPointer>
#include <QProcess>
#include <QPushButton>
#include <QToolButton>
#include <QWidgetAction>
#include <array>
#include "sleep.h"

namespace {
enum Action { Close, Minimize, Zoom };
class Lights final : public QObject {
    std::array<QPointer<QToolButton>, 3> buttons;
    QWidget *group;
    bool hover = false;

    void paint(QToolButton *b, int action) {
        static constexpr QRgb colors[] = {0xff5f57, 0xfebc2e, 0x28c840};
        QPainter p(b);
        p.setRenderHint(QPainter::Antialiasing);
        p.translate(b->width()/2., b->height()/2.);
        QColor fill = QColor::fromRgb(colors[action]);
        if (!b->isEnabled()) fill = QColor(145,145,150);
        if (b->isDown()) fill = fill.darker(125);
        p.setPen(QPen(fill.darker(114), .7));
        p.setBrush(fill);
        p.drawEllipse(QPointF(0,0), 6.2, 6.2);
        if (b->hasFocus() && b->focusPolicy() != Qt::NoFocus) {
            p.setPen(QPen(b->palette().highlight(), 1));
            p.setBrush(Qt::NoBrush);
            p.drawEllipse(QPointF(0,0), 8, 8);
        }
        if ((!hover && !b->underMouse()) || !b->isEnabled()) return;
        const QColor ink = fill.darker(275);
        p.setPen(QPen(ink, 1.35, Qt::SolidLine, Qt::RoundCap));
        if (action == Close) {
            p.drawLine(QPointF(-2.45,-2.45), QPointF(2.45,2.45));
            p.drawLine(QPointF(-2.45,2.45), QPointF(2.45,-2.45));
        } else if (action == Minimize) {
            p.drawLine(QPointF(-3.2,0), QPointF(3.2,0));
        } else {
            p.setPen(Qt::NoPen);
            p.setBrush(ink);
            for (int i = 0; i < 2; ++i) {
                if (b->window()->isMaximized())
                    p.drawPolygon(QPolygonF{{-.6,-.6},{-.6,-4},{-4,-.6}});
                else
                    p.drawPolygon(QPolygonF{{-3,-3},{1.5,-3},{-3,1.5}});
                p.rotate(180);
            }
        }
    }
    bool eventFilter(QObject *o, QEvent *e) override {
        if (o == group) {
            if (e->type() == QEvent::Enter || e->type() == QEvent::Leave) {
                hover = e->type() == QEvent::Enter;
                for (auto &b : buttons) if (b) b->update();
            }
        } else if (e->type() == QEvent::Paint) {
            for (int i=0; i<3; ++i) if (buttons[i] == o) {
                paint(buttons[i], i);
                return true;
            }
        }
        return false;
    }
public:
    Lights(QWidget *g, QToolButton *close, QToolButton *mini, QToolButton *zoom)
        : QObject(g), buttons{close, mini, zoom}, group(g) {
        g->installEventFilter(this);
        for (auto &b : buttons) b->installEventFilter(this);
    }
};

void place(QBoxLayout *row, QWidget *w, int index) {
    const int old = row->indexOf(w);
    if (old >= 0 && old != index) {
        const int stretch = row->stretch(old);
        row->insertItem(index, row->takeAt(old));
        row->setStretch(index, stretch);
    }
}

// Reuse the small kitten from Ramtop's art.rs at its original pixel scale.
QIcon kitten() {
    static const char *rows[] = {
        ".##.......##.", ".#f##...##f#.", ".#pf#####fp#.", ".#ffffsffff#.",
        "#fffffsfffff#", "#ff#fffff#ff#", "#ff#fwwwf#ff#", "#fppww#wwppf#",
        ".##wwwwwww##.", "...#######..."
    };
    QPixmap pixels(26,20);
    pixels.fill(Qt::transparent);
    QPainter p(&pixels);
    for (int y=0; y<10; ++y) for (int x=0; x<13; ++x) {
        const char c = rows[y][x];
        if (c == '.') continue;
        p.fillRect(x*2,y*2,2,2,QColor::fromRgb(
            c=='#' ? 0x462936 : c=='f' ? 0xffc481 : c=='s' ? 0x98645d :
            c=='p' ? 0xff9196 : 0xffedcd));
    }
    p.end();
    return QIcon(pixels);
}

void addMemoryButton(QWidget *bar, Rose::Sleep &sleep) {
    auto *row = qobject_cast<QHBoxLayout *>(bar->layout());
    if (!row || bar->findChild<QToolButton *>("RoseRamtop")) return;
    const auto path = QDir::homePath() + "/.local/bin/ramtop";
    if (!QFileInfo(path).isExecutable()) return;
    auto *cat = new QToolButton(bar);
    cat->setObjectName("RoseRamtop");
    cat->setAutoRaise(true);
    cat->setAccessibleName("RAMtop");
    cat->setToolTip("Buka RAMtop\nKlik kanan untuk memori Ladybird dan hibernasi tab");
    cat->setFixedSize(34,28);
    cat->setIconSize(QSize(26,20));
    cat->setIcon(kitten());
    auto *feedback = bar->findChild<QToolButton *>("LadybirdFeedbackButton");
    row->insertWidget(feedback ? row->indexOf(feedback) : row->count(),cat);
    auto open = [cat,path] {
        if (!QProcess::startDetached(path,QStringList{}))
            QMessageBox::warning(cat,"RAMtop","RAMtop tidak bisa dibuka.");
    };
    QObject::connect(cat,&QToolButton::clicked,cat,open);
    cat->setContextMenuPolicy(Qt::CustomContextMenu);
    auto *menu = new QMenu(cat);
    auto *header = new QWidgetAction(menu);
    auto *usage = new QLabel("Ladybird",menu);
    usage->setTextFormat(Qt::PlainText);
    usage->setContentsMargins(12,6,12,6);
    usage->setMinimumWidth(245);
    header->setDefaultWidget(usage);
    header->setEnabled(false);
    menu->addAction(header);
    usage->setEnabled(true);
    menu->addSeparator();
    menu->addAction("Buka RAMtop",cat,open);
    menu->addAction("Atur hibernasi otomatis…",cat,[]{
        QProcess::startDetached(QCoreApplication::applicationFilePath(),{"about:settings#memory"});
    });
    sleep.addOption(menu);
    // Snapshot on request only. Don't block the GUI or start a polling service.
    auto *read = new QProcess(menu);
    read->setProgram(path);
    read->setArguments({"--ladybird"});
    QObject::connect(read,&QProcess::finished,menu,[usage,read](int code,QProcess::ExitStatus status) {
        auto value = QString::fromUtf8(read->readAllStandardOutput()).trimmed();
        usage->setText(code == 0 && status == QProcess::NormalExit && !value.isEmpty()
            ? "Ladybird · " + value : "Memori tidak tersedia");
    });
    QObject::connect(read,&QProcess::errorOccurred,menu,[usage]{usage->setText("Memori tidak tersedia");});
    QObject::connect(cat,&QWidget::customContextMenuRequested,cat,[cat,read,menu,usage] {
        usage->setText("Ladybird · Mengukur memori…");
        if (read->state()==QProcess::NotRunning) read->start();
        menu->popup(cat->mapToGlobal(QPoint(0,cat->height()+4)));
    });
}

// The Hub may decline a discard without reporting which condition blocked it.
// Offer the target tab's own actions, never force-enable the discard itself.
struct TabActions {
    QPointer<QAction> fresh, reload, unpin;
};

TabActions tabActions(QMenu *menu) {
    TabActions actions;
    for (auto *item : menu->actions()) {
        auto name = item->text().section('\t',0,0).remove('&');
        if (name == "New Tab Below" || name == "New Tab to the Right") actions.fresh=item;
        if (name == "Reload") actions.reload=item;
        if (name == "Unpin Tab") actions.unpin=item;
    }
    return actions;
}

void explainHibernation(QMenu *menu) {
    auto actions = tabActions(menu);
    auto *box = new QMessageBox(menu->parentWidget());
    box->setAttribute(Qt::WA_DeleteOnClose);
    box->setWindowTitle("Hibernasi Tab");
    box->setText("Tab ini belum bisa dihibernasikan.");
    auto *cancel = box->addButton("Batal",QMessageBox::RejectRole);
    box->setDefaultButton(cancel);
    box->setEscapeButton(cancel);
    auto offer = [box](const QString &text, QPointer<QAction> target, QMessageBox::ButtonRole role) {
        if (!target || !target->isEnabled()) return;
        auto *button=box->addButton(text,role);
        QObject::connect(button,&QPushButton::clicked,box,[target] {
            if (target && target->isEnabled()) target->trigger();
        });
    };
    if (actions.unpin) {
        box->setInformativeText("Lepas sematan tab ini, lalu coba hibernasi lagi.");
        offer("Lepas sematan",actions.unpin,QMessageBox::AcceptRole);
    } else {
        box->setInformativeText(
            "Buka tab dari situs berbeda di jendela ini, lalu klik kanan tab semula. "
            "Tunggu hingga halaman selesai dimuat dan tutup DevTools jika terbuka.\n\n"
            "Jika pernah mengetik di halaman itu, simpan draf dan tunggu respons selesai. "
            "Muat ulang hanya jika siap kehilangan isian yang belum disimpan, lalu coba hibernasi lagi.");
        offer("Buka tab baru",actions.fresh,QMessageBox::AcceptRole);
        offer("Muat ulang tab",actions.reload,QMessageBox::DestructiveRole);
    }
    box->open();
}

void prepareHibernation(QMenu *menu) {
    for (auto *action : menu->actions()) {
        const QString text = action->text();
        if (text.startsWith("&Unload This and ") && text.endsWith(" from the Same Site")) {
            bool ok = false;
            const int peers = text.section(' ',3,3).toInt(&ok);
            if (ok && peers > 0)
                action->setText(QString("☾  &Hibernasi tab ini dan %1 tab lain di situs yang sama").arg(peers));
            return;
        }
        if (text != "&Unload Tab") continue;
        if (action->isEnabled()) {
            action->setText("☾  &Hibernasi Tab");
            action->setToolTip("Lepaskan memori hingga tab dibuka kembali");
            return;
        }
        const auto actions = tabActions(menu);
        if (!actions.reload || !actions.reload->isEnabled()) {
            action->setText("☾  Tab belum dimuat");
            return;
        }
        // Ladybird recomputes eligibility on aboutToShow. Restore its own item
        // on hide so the next menu reflects the latest tab and process state.
        auto *help = menu->findChild<QAction *>("RoseHibernateHelp",Qt::FindDirectChildrenOnly);
        if (!help) {
            help = new QAction("☾  &Hibernasi Tab…",menu);
            help->setObjectName("RoseHibernateHelp");
            menu->insertAction(action,help);
            QObject::connect(help,&QAction::triggered,menu,[menu]{explainHibernation(menu);});
            QObject::connect(menu,&QMenu::aboutToHide,action,[action,help] {
                help->setVisible(false);
                action->setVisible(true);
            });
        }
        action->setVisible(false);
        help->setVisible(true);
        return;
    }
}

class ToolbarFilter final : public QObject {
    Rose::Sleep sleep;
    bool eventFilter(QObject *o, QEvent *e) override {
        if (e->type() != QEvent::Show || !o->isWidgetType()) return false;
        auto *g = static_cast<QWidget *>(o);
        auto name = g->objectName();
        if (name == "LadybirdNavigationToolbar") addMemoryButton(g,sleep);
        if (auto *tabs=qobject_cast<QTabBar *>(g)) sleep.attach(tabs);
        if (auto *menu = qobject_cast<QMenu *>(g)) prepareHibernation(menu);
        if (name != "LadybirdToolbarWindowControls" && name != "LadybirdTabStripWindowControls"
            && name != "LadybirdMenuBarWindowControls") return false;
        auto *row = qobject_cast<QHBoxLayout *>(g->layout());
        if (!row || row->count() != 3) return false;
        QToolButton *close=nullptr, *mini=nullptr, *zoom=nullptr;
        for (int i=0; i<3; ++i) {
            auto *b = qobject_cast<QToolButton *>(row->itemAt(i)->widget());
            if (!b) return false;
            if (b->objectName() == "LadybirdCloseWindowButton") close=b;
            else if (b->toolTip()=="Minimize") mini=b;
            else if (b->toolTip()=="Maximize" || b->toolTip()=="Restore") zoom=b;
        }
        if (!close || !mini || !zoom) return false;
        if (!g->property("roseControls").toBool()) {
            new Lights(g, close, mini, zoom);
            g->setProperty("roseControls",true);
        }
        place(row,close,0);
        place(row,mini,1);
        for (auto *b : {close, mini, zoom}) b->setFixedWidth(21);
        row->setSpacing(0);
        row->setContentsMargins(3,0,5,0);
        g->setFixedWidth(71);
        auto *bar=g->parentWidget();
        if (bar && name=="LadybirdToolbarWindowControls") {
            auto *outer = qobject_cast<QHBoxLayout *>(bar->layout());
            if (outer && outer->indexOf(g)>=0) {
                place(outer,g,0);
                auto *rule=bar->findChild<QWidget *>("LadybirdToolbarWindowControlsSeparator",Qt::FindDirectChildrenOnly);
                if (rule) place(outer,rule,1);
            }
        }
        return false;
    }
};
}

class RosePlugin final : public QGenericPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QGenericPluginFactoryInterface_iid FILE "controls.json")
public:
    QObject *create(const QString &, const QString &) override {
        if (!QCoreApplication::applicationFilePath().endsWith("/ladybird")) return nullptr;
        auto *filter=new ToolbarFilter;
        qApp->installEventFilter(filter);
        return filter;
    }
};
#include "controls.moc"
