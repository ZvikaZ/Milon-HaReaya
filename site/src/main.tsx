import { render } from 'preact';
import './styles.css';
import './state';
import { App } from './app';

render(<App />, document.getElementById('app')!);
