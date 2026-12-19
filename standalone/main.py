import sys
if __name__ == "__main__":
    if "--smoke" in sys.argv:
        import tempfile
        from jarvis_app.store import Store
        from jarvis_app.policy import requires_approval
        from jarvis_app.model import Ollama
        from jarvis_app.desktop import active_window
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); s.remember("smoke test"); assert s.memories("smoke")
            j=s.enqueue("test"); assert s.transition(j,"queued","running")
            s.close(); s=Store(d); assert s.jobs()[0]["state"]=="paused"; s.close()
            assert requires_approval("send")
        sys.exit(0)
    from jarvis_app.app import main
    main()
